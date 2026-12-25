#!/usr/bin/env python3
"""Prepare outreach from reviewed business evidence and live preview QA; never sends."""
import argparse, csv, html, re
from pathlib import Path
from urllib.parse import urlsplit, urljoin, urlunsplit
from urllib.request import Request, build_opener
from collections import deque
import refill
from preview_qa import BASE, inspect, NoRedirect

PREVIEW_BASE=BASE+"assets/previews/"
OFFER="I went ahead and put together a clean, modern website that I think better represents your business."
CLOSE="If you like it, you can have it. No worries otherwise."
OPT_OUT="Not interested? Reply STOP and I won’t email you again."

def clean(value,label):
    value=str(value or "").strip()
    if not value or len(value)>300 or re.search(r"[\r\n<>]|\{\{",value):
        raise ValueError("Missing or malformed "+label)
    return value

def evidence(url):
    return urlsplit(str(url or "")).scheme in {"http","https"} and bool(urlsplit(str(url or "")).hostname)

def validated_identity(row):
    if row.get("status")!="staged" or row.get("verification")!="valid":
        raise ValueError("Not a staged verified prospect")
    if not row.get("qualification"):raise ValueError("Qualification missing")
    email=clean(row.get("email"),"business email")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email):raise ValueError("Invalid email format")
    if row.get("verification_email","").casefold()!=email.casefold():raise ValueError("Verification not tied to this address")
    p=row.get("profile") or {}
    slug=clean(p.get("preview_id"),"preview identity")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,100}",slug) or p.get("prospect_id")!=row.get("id"):
        raise ValueError("Profile identity mismatch")
    expected=PREVIEW_BASE+slug+"/"
    if row.get("preview_url")!=expected:raise ValueError("Preview URL mismatch")
    company=clean(p.get("brand"),"company")
    if refill.norm_brand(company)!=refill.norm_brand(row.get("company","")):
        raise ValueError("Company identity mismatch")
    if not evidence(p.get("about_source")):raise ValueError("Business evidence missing")
    return p,email,company,expected

def fetch(url,asset=False):
    with build_opener(NoRedirect()).open(Request(url,headers={"User-Agent":"HardHatz-own-preview-QA/1.0"}),timeout=10) as res:
        if res.status!=200:raise ValueError("Preview not accessible")
        if asset:
            if not res.read(1):raise ValueError("Empty preview asset")
            return ""
        return res.read(3_000_000).decode("utf-8")

def canon(u):
    p=urlsplit(u)
    return urlunsplit((p.scheme,p.netloc,p.path,p.query,""))

def live_qa(expected,company,asset_cache):
    queue=deque([expected]);seen=set();assets=set();titles=set()
    while queue:
        url=queue.popleft()
        if url in seen:continue
        if len(seen)>=24:raise ValueError("Unexpected number of preview pages")
        content=fetch(url);page,errors=inspect(content)
        if errors:raise ValueError("Preview page failed QA: "+", ".join(errors))
        title="".join(page.title).strip()
        if company.casefold() not in title.casefold() or title in titles:
            raise ValueError("Page title or business identity mismatch")
        titles.add(title);seen.add(url)
        for kind,ref in page.refs:
            if ref.startswith(("#","data:")):continue
            link=canon(urljoin(url,ref))
            parts=urlsplit(link)
            if kind=="asset":
                if not link.startswith(BASE) or parts.hostname!=urlsplit(BASE).hostname:
                    raise ValueError("External preview asset")
                assets.add(link)
            elif link.startswith(expected) and (parts.path.endswith("/") or parts.path.endswith(".html")):
                if link not in seen:queue.append(link)
    if len(seen)<6:raise ValueError("Missing expected preview pages")
    if len(assets)>100:raise ValueError("Unexpected number of preview assets")
    for asset in assets-asset_cache:
        fetch(asset,asset=True);asset_cache.add(asset)
    return {"pages":len(seen),"assets":len(assets),"passed":True,"checked_at":refill.stamp()}

def compose(row,address,check,asset_cache):
    p,email,company,url=validated_identity(row)
    if not str(address).strip() or len(str(address))>300:raise ValueError("Business mailing address missing")
    services=[]
    for svc in p.get("services",[]):
        n=clean(svc.get("name"),"service")
        if evidence(svc.get("source")) and company.casefold() not in n.casefold():services.append(n)
    if not services:raise ValueError("No service with source evidence")
    keywords=[n[0].lower()+n[1:] if not n.isupper() else n for n in services[:2]]
    what=" and ".join(keywords)
    area=str(p.get("area_short") or "").strip()
    if area and evidence(p.get("area_source")) and company.casefold() not in area.casefold() and not re.search(r"[\r\n<>]|\{\{",area):
        fact=f"I saw you offer {what} in {area}."
    else:fact=f"I saw you offer {what}."
    opening=f"{fact} {OFFER}"
    if company.casefold() in opening.casefold() or len(opening)>400:raise ValueError("Personalized opening needs review")
    qa=check(url,company,asset_cache)
    if qa.get("passed") is not True:raise ValueError("Preview QA did not pass")
    greeting=company+" team"
    body=(f"Hey {greeting},\n\n{opening}\n\nYou can take a look at it here: {url}\n\n{CLOSE}\n\n"
          f"Agora\nHardHatz Web Design\n\n{address.strip()}\n{OPT_OUT}")
    html_body="<p>Hey "+html.escape(greeting)+",</p><p>"+html.escape(opening)+"</p><p>You can take a look at it <a href=\""+html.escape(url,quote=True)+"\">here</a>.</p><p>"+html.escape(CLOSE)+"</p><p>Agora<br>HardHatz Web Design</p><p>"+html.escape(address.strip()).replace("\n","<br>")+"<br>"+html.escape(OPT_OUT)+"</p>"
    draft={"subject":"New website for "+company,"to":email,"body":body,"body_html":html_body,"salutation":greeting,"opening":opening,"company":company,"demo_url":url}
    return draft,qa

def prepare(store,address,limit=100,check=live_qa,target=300):
    # Existing approved and scheduled contacts are untouched.
    gap=max(0,target-refill.stats(store.state,target)["ready"])
    count={"prepared":0,"waiting":0};asset_cache=set()
    rows=[r for r in store.state["rows"] if r.get("status")=="staged"][:min(max(0,limit),gap,100)]
    for r in rows:
        try:
            draft,qa=compose(r,address,check,asset_cache)
            r.update(draft=draft,qa=qa,status="ready",draft_approval="pending_batch_approval",ready_at=refill.stamp())
            r.pop("draft_hold_note",None)
            count["prepared"]+=1
        except Exception as e:
            r["draft_hold_note"]=str(e)[:180] if isinstance(e,ValueError) else "Published preview unavailable or not yet deployed"
            count["waiting"]+=1
        store.save()
    return count

def export(store,path):
    fields=["email","company","salutation","opening","demo_url","variant"]
    rows=[]
    for r in store.state["rows"]:
        if r.get("status")!="ready":continue
        d=r.get("draft") or {}
        if not d.get("opening") or not d.get("salutation") or not d.get("demo_url"):continue
        rows.append(dict(email=d["to"],company=d.get("company",r["company"]),salutation=d["salutation"],opening=d["opening"],demo_url=d["demo_url"],variant="A"))
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    return len(rows)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--state",type=Path,required=True);a.add_argument("--mailing-address-file",type=Path,required=True);a.add_argument("--limit",type=int,default=100)
    args=a.parse_args()
    with refill.Store(args.state) as st:
        counts=prepare(st,args.mailing_address_file.read_text(),args.limit)
        counts["exported"]=export(st,args.state/"ready-bulko-drafts.csv")
        print(counts)
if __name__=="__main__":main()
