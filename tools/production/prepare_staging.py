#!/usr/bin/env python3
"""Extract one proposal into a standalone, non-live site at its own root."""
import argparse
import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parents[2]
PUBLIC_EXTENSIONS = {".html", ".css", ".js", ".webp", ".png", ".jpg", ".jpeg", ".svg", ".woff", ".woff2", ".ico"}
PREVIEWS = ROOT / "assets" / "previews"
# Rewrite HTML attributes and CSS asset references; never touch external links.
ATTR = re.compile(r'(?P<before>\b(?:href|src)\s*=\s*)(?P<q>["\'])(?P<url>[^"\']+)(?P=q)', re.I)
CSS = re.compile(r'(?P<before>\burl\(\s*)(?P<q>["\']?)(?P<url>[^)"\']+)(?P=q)(?P<after>\s*\))', re.I)

def inside(path, base):
    return path == base or base in path.parents

def build(preview_id, output):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,100}", preview_id):
        raise ValueError("Use an existing preview folder ID.")
    source = (PREVIEWS / preview_id).resolve()
    output = Path(output).resolve()
    if output.exists() or inside(output, ROOT / "assets"):
        raise ValueError("Choose a fresh output folder outside the published assets.")
    if not inside(source, PREVIEWS.resolve()) or not (source / "index.html").is_file():
        raise ValueError("Unknown preview ID.")
    paths = sorted(source.rglob("*"))
    if any(p.is_symlink() for p in paths):
        raise ValueError("Symlinks are not allowed.")
    files = [p for p in paths if p.is_file()]
    if any(p.suffix.lower() not in PUBLIC_EXTENSIONS or any(n.startswith(".") for n in p.relative_to(source).parts) for p in files):
        raise ValueError("Unexpected non-public file in preview; review before exporting.")
    html_files = [p for p in files if p.suffix.lower() == ".html"]
    for p in html_files:
        page = p.read_text()
        # Never export a page if preview-only protections are missing.
        if not all(x in page for x in ('noindex,nofollow', "connect-src 'none'", "form-action 'none'")):
            raise ValueError(f"Missing preview protections: {p.relative_to(source)}")
    output.parent.mkdir(parents=True, exist_ok=True)
    pending = {}
    pages = []
    def rewrite_url(url, original):
        parsed = urlsplit(url)
        if parsed.scheme or parsed.netloc or not parsed.path:
            return url
        path = (ROOT / unquote(parsed.path.lstrip("/")) if parsed.path.startswith("/") else
                original.parent / unquote(parsed.path)).resolve()
        if inside(path, source):
            relative = path.relative_to(source)
            if not path.is_file() and not (path / "index.html").is_file():
                raise ValueError(f"Missing page or asset: {url} in {original.name}")
            # Existing preview-internal relative links work after relocation too.
            if not parsed.path.startswith("/"):
                return url
            target = "/" + relative.as_posix()
        else:
            # Allow only the exact shared stylesheet or master image/CSS/JS assets.
            allowed = path == PREVIEWS / "proposal.css" or (
                inside(path, ROOT / "assets" / "templates") and
                path.suffix.lower() in {".css", ".js", ".webp", ".png", ".jpg", ".jpeg", ".svg", ".woff", ".woff2"})
            if not allowed or not path.is_file():
                raise ValueError(f"Unexpected or missing shared reference: {url}")
            relative = path.relative_to(ROOT)
            pending[path] = relative
            target = "/" + relative.as_posix()
        if parsed.path.endswith("/") and not target.endswith("/"):
            target += "/"
        return target + ("?" + parsed.query if parsed.query else "") + ("#" + parsed.fragment if parsed.fragment else "")
    def rewrite(text, original):
        def sub(match):
            d = match.groupdict()
            return d["before"] + d["q"] + rewrite_url(d["url"], original) + d["q"] + (d.get("after") or "")
        return CSS.sub(sub, ATTR.sub(sub, text))
    # Build in a temp folder so failure never produces a partial delivery.
    with tempfile.TemporaryDirectory(prefix="hh-stage-", dir=output.parent) as tmp:
        stage = Path(tmp) / "site"
        stage.mkdir()
        for p in files:
            rel = p.relative_to(source)
            dest = stage / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if p.suffix.lower() in {".html", ".css"}:
                dest.write_text(rewrite(p.read_text(), p))
            else:
                shutil.copy2(p, dest)
            if p in html_files:
                pages.append("/" + (rel.parent.as_posix() + "/" if rel.parent != Path(".") else ""))
        copied = set()
        while pending.keys() - copied:
            for p in sorted(pending.keys() - copied):
                rel = pending[p]
                dest = stage / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                if p.suffix.lower() == ".css":
                    dest.write_text(rewrite(p.read_text(), p))
                else:
                    shutil.copy2(p, dest)
                copied.add(p)
        (stage / "robots.txt").write_text("User-agent: *\nDisallow: /\n")
        # Audit root-relative references against the staged site, including CSS.
        for p in stage.rglob("*"):
            if p.suffix in {".html", ".css"}:
                for regex in (ATTR, CSS):
                    for match in regex.finditer(p.read_text()):
                        url = urlsplit(match.group("url"))
                        if url.scheme or url.netloc or not url.path:
                            continue
                        absolute = (stage / unquote(url.path.lstrip("/")) if url.path.startswith("/") else
                                    p.parent / unquote(url.path)).resolve()
                        if not inside(absolute, stage) or not (absolute.is_file() or (absolute / "index.html").is_file()):
                            raise ValueError(f"Broken isolated reference: {match.group('url')} in {p.relative_to(stage)}")
        manifest = {"status": "STAGING_ONLY", "preview_id": preview_id, "pages": sorted(pages),
                    "files": {p.relative_to(stage).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in sorted(stage.rglob("*")) if p.is_file()},
                    "protections": ["noindex,nofollow", "disabled form network requests", "robots disallow all"]}
        stage.rename(output)
    return manifest

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preview_id")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.preview_id, args.out), indent=2))
