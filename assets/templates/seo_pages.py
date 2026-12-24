#!/usr/bin/env python3
"""Extend the existing static master/proposal with crawlable, noindex preview pages.

Uses the already rendered homepage as the authority for business-specific claims.
Does not change official contact info, logos, consent, booking or indexing protections.
"""
from pathlib import Path
import html
import json
import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
CONTENT = json.loads((ROOT / "seo_content.json").read_text())
STYLE = (ROOT / "seo-pages.css").read_text() if (ROOT / "seo-pages.css").exists() else ""
ESC = lambda s: html.escape(str(s), quote=True)
def plain(s): return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()
def first(pattern, text, default=""):
    m = re.search(pattern,text,re.S)
    return m.group(1) if m else default
def slug(s):
    s = unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower().replace("&"," and ")
    return re.sub(r'[^a-z0-9]+','-',s).strip('-')[:75] or "service"

def extract(markup):
    title = plain(first(r'<title>(.*?)</title>',markup))
    brand = title.split(" | ")[0]
    if not brand: raise ValueError("Missing brand")
    cards = re.findall(r'<article class="service-card[^"]*">.*?</article>',markup,re.S)
    services=[]; taken=set()
    for i,c in enumerate(cards,1):
        name = plain(first(r'<h3>(.*?)</h3>',c)); desc = plain(first(r'<p>(.*?)</p>',c))
        if not name or not desc: raise ValueError("Missing service card fields")
        path=slug(name); base=path; n=2
        while path in taken: path=f"{base}-{n}"; n+=1
        taken.add(path)
        slot=first(r'service-photo photo-([1234])',c,str(i))
        alt=plain(first(r'aria-label="([^"]+)"',c,"Illustrative service image"))
        services.append(dict(name=name,description=desc,slug=path,slot=slot,alt=alt))
    if not services: raise ValueError("Missing services")
    area=first(r'<div class="about-panel">.*?<h2>(.*?)</h2>',markup)
    area_desc=first(r'<div class="about-panel">.*?<p>(.*?)</p>',markup)
    registry="BUSINESS LOCATION</div>" in markup
    master="hh-prospect" not in markup
    if master:
        area=first(r'<div class="eyebrow"><span class="eyebrow-line"></span>\s*SERVING (.*?) &amp; NEARBY COMMUNITIES',markup)
        area=plain(area).title()
        area_desc="Ask whether your address is in the service area."
    about=first(r'<div class="about-copy">.*?<p>(.*?)</p>',markup)
    if not about:
        about=first(r'<div class="owner-copy">.*?<p>(.*?)</p>',markup,first(r'<meta name="description" content="([^"]+)"',markup))
    faq=[(plain(q),plain(a)) for q,a in re.findall(r'<details><summary>(.*?)</summary><p>(.*?)</p></details>',markup,re.S)]
    return dict(brand=brand,services=services,area=plain(area),area_desc=plain(area_desc),about=plain(about),faq=faq,registry=registry,master=master)

def link(path,label,css=""):
    return f'<a href="{ESC(path)}"'+(f' class="{css}"' if css else "")+f'>{ESC(label)}</a>'

def shared_style(markup):
    if 'id="hh-seo-style"' not in markup:
        markup=markup.replace("</head>",f'<style id="hh-seo-style">{STYLE}</style>\n</head>',1)
    return markup

def home(markup,d):
    if 'data-seo-link' in markup: return markup
    for s in d["services"]:
        name=ESC(s["name"]); path="services/"+s["slug"]+"/"
        # Preserve the existing service CTA, add a non-competing detail link.
        pattern=r'(<article class="service-card[^"]*">.*?<h3>'+re.escape(name)+r'</h3>.*?)(</article>)'
        markup,n=re.subn(pattern,lambda m:m[1]+f'<a class="seo-card-link" data-seo-link href="{path}">Explore {name} <span aria-hidden="true">↗</span></a>'+m[2],markup,count=1,flags=re.S)
        if n!=1: raise ValueError("Service link injection failed: "+s["name"])
        markup=markup.replace(f'<a href="#services">{name}</a>',f'<a href="{path}">{name}</a>')
    markup=markup.replace('<a href="#services">Services</a>','<a href="services/">Services</a>',1)
    markup=markup.replace('<a href="#about">About</a>','<a href="about/">About</a>',1)
    markup=markup.replace('<a href="#faq">FAQs</a>','<a href="faq/">FAQs</a>',1)
    # Keep in-page links from the homepage where appropriate; add crawlable footer navigation.
    markup=markup.replace('<a href="#faq">Common questions</a>','<a href="faq/">Common questions</a><a href="about/">About us</a><a href="contact/">Contact</a>')
    markup=re.sub(r'<a href="(?:#about|#local)">(?:Service area|Business location)</a>',
                  '<a href="service-area/">'+("Business location" if d["registry"] else "Service area")+'</a>',markup,count=1)
    return shared_style(markup)

def content_for(s):
    key=s["name"].lower()
    # Specific repair/install etc. take precedence over broad test phrase.
    for k in ("grease-trap-pumping","backflow-installation","backflow-repair","septic-inspection","septic-repair","septic-pumping","backflow-testing"):
        v=CONTENT[k]
        if any(m in key for m in v["match"]): return v
    return dict(
        intro="The scope of a service can vary by property, equipment and local rules. Share what you need so the provider can confirm the work, availability and price before you schedule.",
        when=["You need help with the service described above.", "A property or equipment issue needs attention.", "You need to confirm the scope, timing or requirements for your visit."],
        prepare=["Share the property address and describe what you need.", "Tell the provider about access, past work or deadlines.", "Confirm what is included, what information is needed and the expected cost."],
        faq=[["What is included in this service?","Ask the provider about the scope of the work before booking. The exact tasks depend on your property and situation."],["How much will it cost?","The provider can quote the work after reviewing access, scope and any other needs."]])

def local_attrs(markup,prefix):
    def rewrite(m):
        attr,val=m.group(1),m.group(2)
        if val.startswith("#"):
            return f'{attr}="{prefix}{val}"' if attr=="href" else m.group(0)
        if not val or val.startswith(("/", "//", "data:")) or urlsplit(val).scheme: return m.group(0)
        return f'{attr}="{prefix}{val}"'
    return re.sub(r'\b(href|src)="([^"]+)"',rewrite,markup)

def head_metadata(head,title,description):
    head=re.sub(r'<title>.*?</title>',f'<title>{ESC(title)}</title>',head,count=1,flags=re.S)
    head=re.sub(r'<meta name="description" content="[^"]*">',f'<meta name="description" content="{ESC(description)}">',head,count=1)
    return head.replace("</head>",f'<meta property="og:title" content="{ESC(title)}">\n<meta property="og:description" content="{ESC(description)}">\n</head>',1)

def qa_list(qa):
    if not qa: return ""
    return '<div class="questions">'+''.join(f'<details><summary>{ESC(q)}</summary><p>{ESC(a)}</p></details>' for q,a in qa)+'</div>'

def service_cards(d,prefix,exclude=None):
    cards=[]
    for s in d["services"]:
        if s["slug"]==exclude: continue
        cards.append(f'<article class="seo-related-card"><h3>{ESC(s["name"])}</h3><p>{ESC(s["description"])}</p>{link(prefix+"services/"+s["slug"]+"/","Explore "+s["name"]+" ↗","seo-card-link")}</article>')
    return '<div class="seo-related-grid">'+''.join(cards)+'</div>' if cards else ""

def section(title,body):
    return f'<section class="seo-panel"><h2>{ESC(title)}</h2>{body}</section>'
def bullets(items):
    return '<ul class="seo-checklist">'+''.join(f'<li>{ESC(s)}</li>' for s in items)+'</ul>'
def cta(service=""):
    attrs=f' data-service="{ESC(service)}"' if service else ""
    return f'<button class="btn" type="button" data-book{attrs}>Request {ESC(service.lower()) if service else "service"}</button>'

def banner(title,description,prefix,label,crumb,service=None):
    photo=f'<div class="seo-photo service-photo photo-{service["slot"]}" role="img" aria-label="{ESC(service["alt"])}"></div>' if service else ''
    crumbs=link(prefix,"Home")+" <span aria-hidden=\"true\">/</span> "
    if service: crumbs+=link(prefix+"services/","Services")+" <span aria-hidden=\"true\">/</span> "
    crumbs+=f'<span aria-current="page">{ESC(crumb)}</span>'
    return f'<section class="hero seo-hero"><div class="wrap"><nav class="seo-breadcrumb" aria-label="Breadcrumb">{crumbs}</nav><div class="seo-hero-grid'+(' with-photo' if photo else '')+f'"><div><div class="eyebrow"><span class="eyebrow-line"></span> {ESC(label)}</div><h1>{ESC(title)}</h1><p>{ESC(description)}</p><div class="hero-actions">{cta(service["name"] if service else "")}{link(prefix+"services/","All services","btn outline") if service else link(prefix+"contact/","Contact","btn outline")}</div></div>{photo}</div></div></section>'

def page(markup,d,rel,title,desc,banner_html,body):
    depth=len(rel.strip("/").split("/"));prefix="../"*depth
    head=first(r'(^.*?</head>)',markup)
    head=head_metadata(local_attrs(head,prefix),title,desc)
    body_open=first(r'(<body[^>]*>)',markup)
    header=first(r'(<header\b.*?</header>)',markup)
    footer=first(r'(<footer\b.*?</body>)',markup)
    if not all((head,body_open,header,footer)): raise ValueError("Required shell missing")
    # No extra loader on navigation: the homepage retains its original animation.
    parts=local_attrs(header,prefix)
    end=local_attrs(footer,prefix).replace(f'href="{prefix}#home">Back to top', 'href="#page-top">Back to top')
    return head+"\n"+body_open+"\n"+parts+f'\n<main id="page-top" class="seo-page">{banner_html}<div class="wrap seo-content">{body}<section class="seo-final"><div><div class="eyebrow blue">READY TO GET STARTED?</div><h2>Let’s talk about your service.</h2><p>Tell the team what you need and ask about availability.</p></div>{cta()}</section></div></main>'+end+"</html>\n"

def generate(markup):
    d=extract(markup);markup=home(markup,d)
    brand=d["brand"]; location=d["area"]; website_area=location and not d["registry"]
    area_suffix=f" in {location}" if website_area else ""
    pages={"index.html":markup}
    def add(rel,title,desc,label,body,s=None):
        prefix="../"*len(rel.strip("/").split("/")); heading=title
        full_title=f"{title} | {brand}"
        pages[rel+"/index.html"]=page(markup,d,rel,full_title,desc,
          banner(heading,desc,prefix,label,(s["name"] if s else title),s),body)
    rel="services"
    add(rel,"Our services"+area_suffix,f"Explore {brand}'s services. Get details about the work, prepare for a visit and ask about scheduling.","OUR SERVICES",
        section("Find the service you need",service_cards(d,"../")))
    for s in d["services"]:
        c=content_for(s); intro=f'<p>{ESC(c["intro"])}</p>'
        body=section("What to know about "+s["name"].lower(),intro)
        body+='<div class="seo-two">'+section("When to ask for help",bullets(c["when"]))+section("How to prepare for your visit",bullets(c["prepare"]))+'</div>'
        body+=section("Common questions",qa_list(c["faq"]))
        other=service_cards(d,"../../",s["slug"])
        if other: body+=section("Other services",other)
        body+=section("Service area",f'<p>{ESC(d["area_desc"] or "Ask the team to confirm service at your address.")}</p>'+link("../../service-area/","Check service coverage ↗","seo-card-link"))
        add("services/"+s["slug"],s["name"]+area_suffix,s["description"],"SERVICE DETAILS",body,s)
    area_title="Business location" if d["registry"] else "Service area"
    area_desc=d["area_desc"] or "Contact the business to confirm whether your address is within its service area."
    add("service-area",area_title+(f": {location}" if location else ""),area_desc,"LOCAL SERVICE",
        section("Planning a visit",f'<p>{ESC(area_desc)}</p>'+bullets(["Share your address when requesting service.","Ask about travel fees and availability for your address.","Share any property access needs or service deadlines."]))+
        section("Services",service_cards(d,"../")))
    add("about","About "+brand,d["about"] or f"Learn about {brand} and its services.","ABOUT US",
        section("Get to know "+brand,f'<p>{ESC(d["about"] or "Ask the team about the work and service options.")}</p>')+
        section("How to plan your service",bullets(["Ask what is included in the work.","Share your property and equipment details.","Confirm the next steps, timing and cost before work starts."]))+
        section("Explore our services",service_cards(d,"../")))
    add("faq","Frequently asked questions",f"Answers to common questions about service, scheduling and preparation from {brand}.","HELP & INFORMATION",
        section("Questions and answers",qa_list(d["faq"]))+section("More service information",service_cards(d,"../")))
    add("contact","Contact "+brand,f"Ask about services, pricing, availability and next steps with {brand}.","GET IN TOUCH",
        section("What to share when requesting service",bullets(["Your name and contact details.","Your property address and the service you need.","Any due date, issue or access details that could affect the visit."])+cta())+
        section("Choose the right service",service_cards(d,"../")))
    return pages

def write(markup,root):
    pages=generate(markup)
    for relative,body in pages.items():
        out=root/relative;out.parent.mkdir(parents=True,exist_ok=True);out.write_text(body,encoding="utf-8")
    return pages

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("paths",nargs="+",type=Path);a=p.parse_args()
    for path in a.paths: print(path,len(write(path.read_text(),path.parent)),"pages")
