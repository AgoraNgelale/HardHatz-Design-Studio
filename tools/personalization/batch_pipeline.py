#!/usr/bin/env python3
"""Stage reviewed proposal profiles and brand decisions with a per-company quality report.
Never contacts prospects, copies logos, or publishes previews automatically.
"""
import argparse, copy, csv, json, hashlib
from collections import Counter
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
import personalize as gen
from auto_brand import resolve as resolve_brand

def host(url):
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")

class Audit(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=[];self.forms=[];self.embeds=[];self.links=[];self.robots=[];self.csp=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if a.get("id"): self.ids.append(a["id"])
        if tag=="form": self.forms.append(a)
        if tag in ("script","img","iframe","embed","object","source"): self.embeds.extend(a.get(k,"") for k in ("src","srcset","data") if a.get(k))
        if tag=="link" and a.get("rel")=="stylesheet": self.embeds.append(a.get("href",""))
        if tag=="a": self.links.append(a.get("href",""))
        if tag=="meta":
            if a.get("name")=="robots": self.robots.append(a.get("content",""))
            if a.get("http-equiv","").lower()=="content-security-policy": self.csp.append(a.get("content",""))

def qa(markup,profile):
    a=Audit();a.feed(markup);errors=[]
    if "noindex,nofollow" not in a.robots: errors.append("index protection absent")
    if not any("connect-src 'none'" in c and "form-action 'none'" in c for c in a.csp): errors.append("CSP missing")
    if not a.forms or any(f.get("method")!="dialog" or f.get("action") for f in a.forms): errors.append("non-demo form")
    if any(x.startswith(("tel:","mailto:","javascript:")) for x in a.links): errors.append("live contact link")
    if any(not x.startswith(("../../templates/","../proposal.css")) for x in a.embeds): errors.append("unapproved remote or local embed")
    if len(a.ids)!=len(set(a.ids)): errors.append("duplicate element ID")
    if profile["website"] not in a.links: errors.append("official site link missing")
    if markup.count('class="trust-icon trust-badge-icon')!=4: errors.append("trust seals missing")
    if (profile.get("brand_palette") is not None)!=("brand-styles.css" in markup): errors.append("theme mismatch")
    if "Not the official site" not in markup: errors.append("concept marker missing")
    if errors: raise ValueError("; ".join(errors))

def stage(profiles,reviews,out,report):
    if not isinstance(profiles,list) or not profiles: raise ValueError("profiles must be a nonempty list")
    if not isinstance(reviews,dict): raise ValueError("brand reviews must be an object keyed by prospect ID")
    counts=Counter(p.get(k) for p in profiles if isinstance(p,dict) for k in ("prospect_id","preview_id"))
    rows=[];rendered=[]
    for p in profiles:
        pid=p.get("prospect_id","unknown") if isinstance(p,dict) else "unknown"
        q=dict(prospect_id=pid,company=p.get("brand","") if isinstance(p,dict) else "",preview_url="",status="HOLD",brand_basis="",style="",sha256="",notes="",brand_status="")
        try:
            p=copy.deepcopy(p)
            if counts[p["prospect_id"]]>1 or counts[p["preview_id"]]>1: raise ValueError("duplicate identity in batch")
            review=reviews.get(pid)
            if review is not None:
                if review.get("identity_reviewed") is not True or host(review["website"])!=host(p["website"]): raise ValueError("brand review identity mismatch")
                for key in ("brand_palette","brand_style"):
                    if key in review:
                        if review[key] is None: p.pop(key,None)
                        else: p[key]=review[key]
            colors,brand_status,brand_note=resolve_brand(p)
            if brand_status in {"needs_brand_review","unavailable_brand_review"}:brand_status="fallback_brand_unclear"
            q["brand_status"]=brand_status
            if colors:p["brand_palette"]=colors
            markup=gen.render(p);qa(markup,p)
            q.update(preview_url=gen.BASE_URL+p["preview_id"]+"/",status="STAGED - human visual and content review",
                     brand_basis=p.get("brand_palette",{}).get("evidence","reviewed palette") if p.get("brand_palette") else brand_status,
                     style=p.get("brand_style",{}).get("category","sans"),
                     sha256=hashlib.sha256(markup.encode()).hexdigest(),notes=brand_note+"; text-only independent wordmark, no logo reuse")
            rendered.append((p,markup))
        except (ValueError,KeyError,TypeError,AttributeError) as e: q["notes"]=str(e)
        rows.append(q)
    if any(p.get("brand_palette") for p,_ in rendered): gen.brand_theme.prepare_styles(gen.TEMPLATES)
    for p,markup in rendered:
        folder=out/p["preview_id"];folder.mkdir(parents=True,exist_ok=True)
        gen.seo_pages.write(markup,folder)
    report.parent.mkdir(parents=True,exist_ok=True)
    with report.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return rows

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("profiles",type=Path);cli.add_argument("--brand-reviews",type=Path)
    cli.add_argument("--out",type=Path,required=True);cli.add_argument("--report",type=Path,required=True)
    a=cli.parse_args()
    profiles=json.loads(a.profiles.read_text())
    reviews=json.loads(a.brand_reviews.read_text()) if a.brand_reviews else {}
    rows=stage(profiles,reviews,a.out,a.report)
    print(f"{sum(r['status'].startswith('STAGED') for r in rows)} staged; {sum(r['status']=='HOLD' for r in rows)} held; private report {a.report}")
