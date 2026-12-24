#!/usr/bin/env python3
"""Finalize a client-approved standalone site for SEO, never a prospect preview.

Requires verified customer-provided identity, actual live forms and a production
HTTPS domain. Writes to an independent output folder; never deploys anything.
"""
import argparse, html, json, re, shutil
from pathlib import Path
from urllib.parse import urlsplit, quote
from xml.etree.ElementTree import Element, SubElement, tostring
from html.parser import HTMLParser

class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.title="";self.h1=0;self.description="";self.in_title=False
        self.feed(text)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="title":self.in_title=True
        if tag=="h1":self.h1+=1
        if tag=="meta" and a.get("name")=="description":self.description=a.get("content","")
    def handle_endtag(self,tag):
        if tag=="title":self.in_title=False
    def handle_data(self,data):
        if self.in_title:self.title+=data

def safe_script(data):
    return json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")

def finalize(source, output, config):
    source=source.resolve();output=output.resolve()
    if source==output or source in output.parents or output.exists():
        raise ValueError("Output must be a new directory separate from the source.")
    if config.get("client_content_approved") is not True:
        raise ValueError("Client must approve business facts, service areas, content and launch first.")
    domain=config["site_url"].rstrip("/")
    u=urlsplit(domain)
    if u.scheme!="https" or not u.hostname or u.path or u.query or u.fragment or u.username or u.password or u.port:
        raise ValueError("site_url must be the HTTPS production domain, without a path.")
    if u.hostname.endswith((".github.io",".example",".test",".invalid")) or u.hostname in ("example.com","example.org","localhost"):
        raise ValueError("Use an approved client production domain, not a demo host.")
    business=config["business_name"].strip()
    if not business or business in ("Clearline","Ironfield"):raise ValueError("Verified client business required")
    if not config.get("verified_public_business_info"):raise ValueError("Verified public business information required")
    schema={"@context":"https://schema.org","@type":"Organization","@id":domain+"/#business","name":business,"url":domain+"/"}
    for key in ("telephone","logo","sameAs"):
        if config.get(key):schema[key]=config[key]
    if config.get("public_business_address"):
        address=config["public_business_address"]
        if not all(address.get(k) for k in ("streetAddress","addressLocality","addressRegion","postalCode","addressCountry")):
            raise ValueError("Public business address must include street, locality, region, postal code and country.")
        schema["@type"]="LocalBusiness";schema["address"]={"@type":"PostalAddress",**address}
    # Never add a home address, self-serving ratings or unverified service coverage.
    if config.get("verified_service_areas"):schema["areaServed"]=config["verified_service_areas"]
    htmlfiles=sorted(source.rglob("*.html"))
    if not htmlfiles or not (source/"index.html").exists():raise ValueError("Missing site homepage.")
    seen=set();prepared={};urls=[]
    for path in htmlfiles:
        rel=path.relative_to(source)
        raw=path.read_text()
        lower=raw.lower()
        if any(marker in lower for marker in ("not the official site","independent design concept","fictional business","sample form","sample phone number","sample complete","no info was sent","form-action 'none'","data-demo-phone","website concept","hh-prospect","illustrative photos","agorangelale.github.io","hardhatz web design")):
            raise ValueError(f"{rel}: remove proposal/demo content and wire the approved real request workflow first.")
        p=Page(raw)
        if p.h1!=1 or not p.title.strip() or not p.description.strip() or p.title.strip() in seen:
            raise ValueError(f"{rel}: missing or duplicate title, description or primary heading")
        seen.add(p.title.strip())
        if rel.name=="index.html":
            route="" if rel.parent==Path(".") else rel.parent.as_posix()+"/"
        else: route=rel.as_posix()
        url=domain+"/"+quote(route,safe="/-");urls.append(url)
        # Unique canonical URL for actual page; don't point client pages to the template.
        raw=re.sub(r'<link\b[^>]*\brel=["\']canonical["\'][^>]*>','',raw,flags=re.I)
        raw=re.sub(r'<meta\b[^>]*\bname=["\']robots["\'][^>]*>','',raw,flags=re.I)
        raw=re.sub(r'<meta\b[^>]*\bproperty=["\']og:(?:title|description|url)["\'][^>]*>','',raw,flags=re.I)
        metadata=f'<link rel="canonical" href="{html.escape(url,quote=True)}">\n<meta name="robots" content="index,follow">\n<meta property="og:title" content="{html.escape(p.title,quote=True)}">\n<meta property="og:description" content="{html.escape(p.description,quote=True)}">\n<meta property="og:url" content="{html.escape(url,quote=True)}">'
        if route=="":
            metadata+=f'\n<script type="application/ld+json">{safe_script(schema)}</script>'
        elif route:
            # Match only the visible breadcrumbs produced by the template.
            crumbs=re.search(r'<nav class="seo-breadcrumb" aria-label="Breadcrumb">.*?</nav>',raw,re.S)
            if crumbs:
                label=re.search(r'aria-current="page">([^<]+)',crumbs.group())
                if label:
                    labels=[("Home",domain+"/")]
                    if route.startswith("services/") and route.count("/")>1:labels.append(("Services",domain+"/services/"))
                    labels.append((html.unescape(label.group(1)),url))
                    breadcrumb={"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":i,"name":x,"item":y} for i,(x,y) in enumerate(labels,1)]}
                    metadata+=f'\n<script type="application/ld+json">{safe_script(breadcrumb)}</script>'
        raw=re.sub(r'</head>',lambda _:metadata+"\n</head>",raw,count=1,flags=re.I)
        prepared[rel]=raw
    sitemap=Element("urlset",xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for url in urls:SubElement(SubElement(sitemap,"url"),"loc").text=url
    shutil.copytree(source,output)
    for rel,raw in prepared.items():(output/rel).write_text(raw,encoding="utf-8")
    (output/"sitemap.xml").write_bytes(tostring(sitemap,encoding="utf-8",xml_declaration=True))
    (output/"robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {domain}/sitemap.xml\n")
    return len(urls)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("output",type=Path);p.add_argument("--config",required=True,type=Path)
    a=p.parse_args();print(f"Prepared {finalize(a.source,a.output,json.loads(a.config.read_text()))} client-approved pages for deployment.")
