#!/usr/bin/env python3
"""Plan, privately archive, and retire independent HardHatz preview folders only.

No CRM writes, email, Git commits, or publishing. The default is read-only.
A reviewed plan token and external archive are required to remove files.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
EXITED = {"not_interested", "opted_out", "invalid_business", "no_reply", "live_client"}
ID = re.compile(r"[a-z0-9][a-z0-9-]{4,100}")
PROSPECT = re.compile(r"HH-\d{4,6}")
ALLOWED_FILES = {".html", ".css", ".js", ".webp", ".png", ".jpg", ".jpeg", ".svg", ".woff", ".woff2", ".ico"}
WAIT_DAYS = 60

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def inspect(folder):
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Preview directory is absent or unsafe")
    files = list(folder.rglob("*"))
    if any(p.is_symlink() for p in files):
        raise ValueError("Symlinks are not allowed")
    entries = []
    pages = 0
    for p in sorted(files):
        if not p.is_file(): continue
        rel = p.relative_to(folder)
        if p.suffix.lower() not in ALLOWED_FILES or any(n.startswith(".") for n in rel.parts):
            raise ValueError("Unexpected file in preview")
        data = p.read_bytes()
        if p.suffix.lower() == ".html":
            pages += 1
            s = data.decode("utf-8")
            if not all(t in s for t in ("noindex,nofollow", "form-action 'none'", "connect-src 'none'", "Not the official site")):
                raise ValueError("Not a protected independent demo")
            if re.search(r'href\s*=\s*["\'](?:tel:|mailto:)',s,re.I):
                raise ValueError("Live contact link; review manually")
        entries.append([rel.as_posix(), hashlib.sha256(data).hexdigest(), len(data)])
    if not pages or not (folder/"index.html").is_file():
        raise ValueError("Missing demo homepage")
    return {"fingerprint":digest(entries),"pages":pages,"bytes":sum(e[2] for e in entries)}

def reason(row, today):
    status = row.get("status")
    # Missing data means hold, never presume a campaign has ended.
    if any(row.get(k) is not False for k in ("active_campaign","open_conversation","onboarding")):
        return "Active or unconfirmed campaign, conversation, or onboarding"
    if row.get("identity_reviewed") is not True or row.get("exit_reviewed") is not True:
        return "Identity and exit need review"
    if status not in EXITED:
        return "Prospect has not exited"
    if status == "no_reply":
        try:
            sent = dt.date.fromisoformat(row["last_outreach_date"])
        except (KeyError, ValueError, TypeError):
            return "Missing last outreach date"
        if (today-sent).days < WAIT_DAYS:
            return "Less than 60 days since last outreach"
    if status == "live_client":
        u = urlsplit(str(row.get("live_site_url", "")))
        if row.get("paying_client") is not True or row.get("live_site_verified") is not True or u.scheme != "https" or not u.hostname or u.username or u.password or u.hostname.endswith("github.io") or u.hostname.endswith("pages.dev"):
            return "Verified, separate production site required"
    elif row.get("paying_client") is not False:
        return "Potential paying client; hold"
    return None

def make_plan(rows, root=ROOT, today=None):
    root = Path(root).resolve()
    previews = root/"assets"/"previews"
    if previews.is_symlink() or previews.resolve() != previews:
        raise ValueError("Unsafe previews root")
    today = today or dt.datetime.now(dt.timezone.utc).date()
    if not isinstance(rows,list) or not rows:
        raise ValueError("Expected a nonempty reviewed list of prospects")
    ids=set(); prospects=set(); eligible=[]; held=[]
    for row in rows:
        if not isinstance(row,dict):
            raise ValueError("Invalid row")
        pid = row.get("prospect_id","")
        name = row.get("preview_id","")
        if not isinstance(pid,str) or not PROSPECT.fullmatch(pid) or not isinstance(name,str) or not ID.fullmatch(name):
            raise ValueError("Invalid prospect or preview ID")
        if name in ids or pid in prospects:
            raise ValueError("Duplicate prospect or preview in manifest")
        ids.add(name); prospects.add(pid)
        entry = {"prospect_id":pid,"preview_id":name,"status":row.get("status")}
        hold = reason(row,today)
        if not hold:
            try:
                folder = previews/name
                if folder.resolve().parent != previews.resolve():
                    raise ValueError("Path escapes previews")
                entry.update(inspect(folder))
            except (ValueError,OSError,UnicodeError) as e:
                hold=str(e)
        if hold:
            held.append({**entry,"reason":hold})
        else:
            eligible.append(entry)
    plan={"eligible":eligible,"held":held}
    plan["approval_token"]=digest(plan)
    return plan

def apply_plan(rows, token, archive_dir, root=ROOT, today=None):
    root=Path(root).resolve()
    archive_dir=Path(archive_dir).expanduser()
    if archive_dir.is_symlink(): raise ValueError("Archive must not be a symlink")
    archive_dir=archive_dir.resolve()
    if archive_dir == root or root in archive_dir.parents:
        raise ValueError("Archive must be outside the public repository")
    plan=make_plan(rows,root,today)
    if token != plan["approval_token"]:
        raise ValueError("Plan changed; make a new dry run and approve it")
    if not plan["eligible"]:
        raise ValueError("No eligible previews")
    archive=archive_dir/("retired-"+token)
    archive.mkdir(parents=True,exist_ok=False)
    previews=root/"assets"/"previews"
    # Copy and verify every backup before removing any source folder.
    for entry in plan["eligible"]:
        name=entry["preview_id"]
        src=previews/name; dest=archive/name
        shutil.copytree(src,dest)
        if inspect(dest)["fingerprint"] != entry["fingerprint"]:
            raise ValueError("Backup verification failed; no previews removed")
    (archive/"retirement-plan.json").write_text(json.dumps(plan,indent=2)+"\n",encoding="utf-8")
    for entry in plan["eligible"]:
        src=previews/entry["preview_id"]
        if inspect(src)["fingerprint"]!=entry["fingerprint"]:
            raise ValueError("Source changed; stop before deleting and review archive")
    for entry in plan["eligible"]:
        shutil.rmtree(previews/entry["preview_id"])
    return archive

def restore(archive, root=ROOT):
    archive=Path(archive).expanduser()
    if archive.is_symlink(): raise ValueError("Unsafe archive")
    archive=archive.resolve()
    root=Path(root).resolve()
    if archive == root or root in archive.parents:
        raise ValueError("Archive must be outside the repository")
    plan=json.loads((archive/"retirement-plan.json").read_text())
    if plan["approval_token"]!=digest({"eligible":plan["eligible"],"held":plan["held"]}):
        raise ValueError("Archive manifest failed verification")
    previews=root/"assets"/"previews"
    if previews.is_symlink() or previews.resolve() != previews: raise ValueError("Unsafe previews root")
    targets=[]
    for entry in plan["eligible"]:
        name=entry["preview_id"]
        if not ID.fullmatch(name): raise ValueError("Unsafe archive preview ID")
        src=archive/name; dst=previews/name
        if inspect(src)["fingerprint"]!=entry["fingerprint"]: raise ValueError("Archive changed")
        if dst.exists() or dst.is_symlink(): raise ValueError("Cannot overwrite existing preview")
        if dst.resolve().parent!=previews.resolve(): raise ValueError("Unsafe restore path")
        targets.append((src,dst))
    for src,dst in targets: shutil.copytree(src,dst)
    return len(targets)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path,nargs="?")
    parser.add_argument("--apply",metavar="APPROVAL_TOKEN")
    parser.add_argument("--archive-dir",type=Path)
    parser.add_argument("--restore",type=Path)
    args=parser.parse_args()
    if args.restore:
        if args.manifest or args.apply: parser.error("Restore is a separate operation")
        print(f"Restored {restore(args.restore)} local previews; no Git changes published.")
        return
    if not args.manifest: parser.error("Provide a private reviewed manifest")
    if args.manifest.resolve().is_relative_to(ROOT):
        parser.error("Store the prospect manifest outside the public repository")
    rows=json.loads(args.manifest.read_text())
    if args.apply:
        if not args.archive_dir: parser.error("--apply requires --archive-dir outside the repo")
        print("Archived at",apply_plan(rows,args.apply,args.archive_dir))
        print("Review git status. Nothing has been committed or published.")
    else:
        print(json.dumps(make_plan(rows),indent=2))

if __name__=="__main__":
    main()
