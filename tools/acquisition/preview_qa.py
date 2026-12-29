#!/usr/bin/env python3
"""Deterministic preview QA. No AI, prospect requests, or email/provider credits."""
import argparse
import concurrent.futures as cf
from html.parser import HTMLParser
from pathlib import Path
import json
import posixpath
import re
import subprocess
import time
from urllib.parse import urljoin, urlsplit, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler

ROOT=Path(__file__).resolve().parents[2]
BASE="https://agorangelale.github.io/HardHatz-Design-Studio/"
PREFIX=urlsplit(BASE).path
PREVIEWS="assets/previews/"
WIDGET_HELPER="assets/previews/nevada-silver-construction/review-widget.html"
WIDGET_HOME="assets/previews/nevada-silver-construction/index.html"
WIDGET_SCRIPT="https://widget.trustmary.com/CF_4NgW34"
WIDGET_CSP="default-src 'none'; script-src 'self' https://widget.trustmary.com https://embed.trustmary.com https://*.trustmary.com 'unsafe-inline'; style-src 'unsafe-inline' https://*.trustmary.com https://fonts.googleapis.com; img-src https: data:; connect-src https://*.trustmary.com; font-src https: data:; frame-src https://*.trustmary.com; form-action 'none'; base-uri 'none'; object-src 'none'"
PILOT=("superior-septic-pumping-rentals-hh0260","best-way-septic-service-35e24827","herring-septic-service-2b74f20b","jim-s-liquid-waste-hauling-7e47723b")

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids=[];self.refs=[];self.forms=[];self.robots=[];self.csp=[];self.title=[];self.in_title=False;self.desc=[];self.h1=0;self.iframes=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if a.get("id"):self.ids.append(a["id"])
        if tag=="title":self.in_title=True
        if tag=="h1":self.h1+=1
        if tag=="meta":
            if a.get("name")=="robots":self.robots += a.get("content","").lower().replace(" ","").split(",")
            if a.get("name")=="description":self.desc.append(a.get("content",""))
            if a.get("http-equiv","").lower()=="content-security-policy":self.csp.append(a.get("content",""))
        if tag=="form":self.forms.append(a)
        if tag=="iframe":self.iframes.append(a)
        if tag=="a" and a.get("href"):self.refs.append(("link",a["href"]))
        if tag in {"img","script","source","iframe","embed","object"}:
            for k in ("src","data"):
                if a.get(k):self.refs.append(("asset",a[k]))
            if a.get("srcset"):
                self.refs.extend(("asset",x.strip().split()[0]) for x in a["srcset"].split(",") if x.strip())
        if tag=="link" and a.get("rel","") in {"stylesheet","icon","preload"} and a.get("href"):
            self.refs.append(("asset",a["href"]))
    def handle_endtag(self,tag):
        if tag=="title":self.in_title=False
    def handle_data(self,s):
        if self.in_title:self.title.append(s)

def inspect(markup,path=None):
    p=Page();p.feed(markup);errors=[]
    if not {"noindex","nofollow"}<=set(p.robots):errors.append("index protection")
    if path==WIDGET_HELPER:
        if p.csp!=[WIDGET_CSP]:errors.append("isolated widget CSP")
        if p.forms or p.iframes:errors.append("isolated widget form or nested frame")
        if p.refs!=[("asset","./trustmary-frame.js?v=2")]:errors.append("unexpected isolated widget asset")
    elif not any("connect-src 'none'" in c and "form-action 'none'" in c for c in p.csp):errors.append("demo CSP")
    if path==WIDGET_HOME and any(urlsplit(f.get("src","")).path=="./review-widget.html" for f in p.iframes):
        if not all(set(f.get("sandbox","").split())=={"allow-scripts","allow-popups","allow-popups-to-escape-sandbox"} and f.get("referrerpolicy")=="no-referrer" for f in p.iframes if urlsplit(f.get("src","")).path=="./review-widget.html"):errors.append("unsafe review widget frame")
    if len(p.ids)!=len(set(p.ids)):errors.append("duplicate IDs")
    if not "".join(p.title).strip():errors.append("missing title")
    if not any(x.strip() for x in p.desc):errors.append("missing description")
    if p.h1!=1:errors.append("expected one H1")
    if any(f.get("method","").lower()!="dialog" or f.get("action") for f in p.forms):errors.append("live form")
    if "Not the official site" not in markup:errors.append("concept notice missing")
    if any(u.lower().startswith(("tel:","mailto:","javascript:")) for _,u in p.refs):errors.append("live contact link")
    return p,errors

def resolve(path,ref):
    u=urlsplit(urljoin(BASE+path,ref))
    if (u.scheme,u.netloc)!=("https",urlsplit(BASE).netloc) or not u.path.startswith(PREFIX):return None
    p=unquote(u.path[len(PREFIX):])
    if p.endswith("/"):p+="index.html"
    return p

def verify_site(folder):
    errors=[];pages=sorted(folder.rglob("*.html"));assets=set();titles=set()
    if not (folder/"index.html").is_file() or len(pages)<2:errors.append("missing home or subpages")
    for f in pages:
        rel=f.relative_to(ROOT).as_posix();p,issues=inspect(f.read_text(encoding="utf-8"),rel)
        errors.extend(f"{rel}: {e}" for e in issues)
        title="".join(p.title).strip()
        if title in titles:errors.append(f"{rel}: repeated title")
        titles.add(title)
        for kind,ref in p.refs:
            if ref.startswith("#") or ref.startswith("data:"):continue
            target=resolve(rel,ref)
            if target is None:
                if kind=="asset":errors.append(f"{rel}: external asset")
                continue
            dest=(ROOT/target).resolve()
            if ROOT not in dest.parents or not dest.is_file():errors.append(f"{rel}: missing {target}")
            elif kind=="asset":assets.add(target)
    return pages,assets,errors

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def live_check(path,html):
    url=BASE+path
    if url.endswith("/index.html"):url=url[:-len("index.html")]
    try:
        with build_opener(NoRedirect()).open(Request(url,headers={"User-Agent":"HardHatz-own-preview-QA/1.0","Cache-Control":"no-cache"}),timeout=12) as r:
            if r.status!=200:return f"{path}: HTTP {r.status}"
            if html:
                content=r.read(3_000_000).decode("utf-8")
                _,errors=inspect(content,path)
                if errors:return f"{path}: live "+", ".join(errors)
                if content.strip()!=(ROOT/path).read_text(encoding="utf-8").strip():return f"{path}: deployment not current"
            else:
                if not r.read(1):return f"{path}: empty asset"
    except Exception as e:return f"{path}: {type(e).__name__}"
    return None

def select(before):
    if not before or before=="0"*40:return [ROOT/PREVIEWS/x for x in PILOT]
    changes=subprocess.check_output(["git","diff","--name-only",before,"HEAD"],cwd=ROOT,text=True).splitlines()
    if any(p.startswith("assets/templates/") or p=="assets/previews/proposal.css" for p in changes):
        return sorted(x for x in (ROOT/PREVIEWS).iterdir() if x.is_dir())
    names={p.split("/")[2] for p in changes if p.startswith(PREVIEWS) and len(p.split("/"))>3}
    if not names and any(p.startswith("tools/acquisition/preview_qa") or p.endswith("preview-qa.yml") for p in changes):names=set(PILOT)
    return [ROOT/PREVIEWS/x for x in sorted(names) if (ROOT/PREVIEWS/x).is_dir()]

def main():
    a=argparse.ArgumentParser();a.add_argument("--before",default="");a.add_argument("--live",action="store_true");a.add_argument("--report",type=Path,default=Path("preview-qa-report.json"));args=a.parse_args()
    folders=select(args.before);results={};all_assets=set();all_pages=[]
    for folder in folders:
        pages,assets,errors=verify_site(folder)
        results[folder.name]={"pages":len(pages),"errors":errors}
        all_assets.update(assets);all_pages.extend(x.relative_to(ROOT).as_posix() for x in pages)
    local_errors=sum(len(x["errors"]) for x in results.values())
    live_errors=[]
    if args.live and not local_errors:
        tasks=[(x,True) for x in all_pages]+[(x,False) for x in sorted(all_assets)]
        # GitHub Pages deployment takes time. Only retry our own preview host.
        for attempt in range(12):
            with cf.ThreadPoolExecutor(max_workers=6) as pool:
                live_errors=[x for x in pool.map(lambda t:live_check(*t),tasks) if x]
            if not live_errors:break
            if attempt<11:time.sleep(15)
    report={"sites":results,"pages":len(all_pages),"unique_assets":len(all_assets),"live_checked":args.live and not local_errors,"live_errors":live_errors}
    args.report.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    return int(bool(local_errors or live_errors))
if __name__=="__main__":raise SystemExit(main())
