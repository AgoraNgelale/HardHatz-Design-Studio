#!/usr/bin/env python3
"""Build sourced, non-live HardHatz proposals in one batch. Python stdlib only."""
import argparse, csv, html, json, re, sys
from pathlib import Path
from string import Template
from urllib.parse import urlsplit
from datetime import date

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "assets/templates"
sys.path.insert(0, str(TEMPLATES))
import build as master
import seo_pages
import brand_theme
import backflow_media
import service_phone

BASE_URL = "https://agorangelale.github.io/HardHatz-Design-Studio/assets/previews/"
ESC = lambda x: html.escape(str(x), quote=True)

def required(value, label, maxlen=200):
    if not isinstance(value, str) or not value.strip() or len(value) > maxlen:
        raise ValueError(f"{label}: expected nonempty text (up to {maxlen} characters)")
    return value.strip()

def source(value):
    u=required(value,"source URL",500)
    p=urlsplit(u)
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise ValueError("Source must be an HTTPS URL")
    return u

def validate(p):
    if p.get("template") not in ("backflow","septic"): raise ValueError("Unknown niche")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{5,63}",p.get("preview_id","")): raise ValueError("Invalid preview ID")
    if not re.fullmatch(r"HH-\d{4,6}",p.get("prospect_id","")): raise ValueError("Invalid prospect ID")
    for key in ("brand","descriptor","area","area_short","headline","accent_headline","description","about"):
        required(p.get(key),key,400)
    source(p["website"]); source(p["about_source"]); source(p["area_source"])
    if p.get("reference_kind", "website") not in ("website", "registry"): raise ValueError("Invalid reference kind")
    date.fromisoformat(p["checked_on"])
    if not 1 <= len(p["services"]) <= 3: raise ValueError("Provide 1–3 sourced services")
    for s in p["services"]:
        required(s["name"],"service name",75); required(s["description"],"service description",230);source(s["source"])
        if s.get("photo_slot",1) not in (tuple(backflow_media.ALTS) if p["template"]=="backflow" else (1,2,3)): raise ValueError("Invalid photo slot")
    if "phone" in p:
        if not re.fullmatch(r"\+1\d{10}",p["phone"]["tel"]): raise ValueError("Invalid US phone")
        if re.sub(r"\D","",p["phone"]["display"]) != p["phone"]["tel"][2:]: raise ValueError("Phone display does not match digits")
        source(p["phone"]["source_url"])
    for f in p.get("facts",[]):
        required(f["label"],"fact label",60);required(f["detail"],"fact detail",180);source(f["source"])
    if len(p.get("facts",[]))>4: raise ValueError("At most 4 source-linked facts")
    if p.get("brand_palette"):
        bp=p["brand_palette"]
        if bp.get("reviewed") is not True or not brand_theme.valid_color(bp.get("primary")) or (bp.get("secondary") and not brand_theme.valid_color(bp.get("secondary"))): raise ValueError("Brand palette needs a reviewed source and valid colors")
        source(bp["source_url"])
    style=p.get("brand_style")
    if style is not None:
        if not isinstance(style,dict) or style.get("reviewed") is not True or style.get("category") not in {"sans","bold","condensed","serif","italic"}: raise ValueError("Brand style needs a reviewed, supported category")
        source(style["source_url"])
    portrait=p.get("owner_portrait")
    if portrait is not None:
        if not isinstance(portrait,dict) or portrait.get("approved") is not True:
            raise ValueError("Owner portrait requires documented permission")
        required(portrait.get("name"),"owner name",100)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}\.(?:webp|jpg|jpeg|png)",portrait.get("filename",""),flags=re.I):
            raise ValueError("Owner portrait must be a local image filename")
        source(portrait.get("source_url"))
    if p.get("reviews"): raise ValueError("Review reuse requires separate client approval; omit from unsolicited proposals")

def render(p):
    validate(p)
    kind=p["template"]
    cfg=json.loads((TEMPLATES/kind/"business.json").read_text())
    cfg.update(brand=p["brand"],descriptor=p["descriptor"],brand_upper=p["brand"].upper(),descriptor_upper=p["descriptor"].upper(),
               community_mode="none",verified_reviews=[],verified_credentials=[],
               headline=p["headline"],accent_headline=p["accent_headline"],description=p["description"],
               area_upper=p["area"].upper(),hero_note=p["services"][0]["name"],hero_note2=p["area_short"],
               photo_title=p["services"][0]["name"],photo_subtitle="Illustrative service photo",
               services_heading="How we can help.",services_intro=f"Explore {p['brand']}'s services in {p['area_short']}.",
               footer_description=f"{p['descriptor']} · {p['area_short']}",
               area_heading=p["area_short"],area_intro=f"Service area: {p['area']}.",area_label1=p["area_short"],area_label2="Ask about your address",
               process_heading="Getting help is simple.",process_intro="Start with the service you need. Share a few details so the team can discuss your request.",
               step2_title="Plan the work",step2_detail="Talk through the job, the timing and any questions before the visit.",
               step3_detail="Ask about the results, any next steps and future service needs.",
               quality_intro="A clear service request helps you make an informed choice. Know what to ask and what to expect before work begins.",
               quality1_title="Understand the job",quality1_detail="Ask what's included and how much the work may cost.",
               quality2_title="Care for your property",quality2_detail="Share access details and any concerns before the visit.",
               quality3_title="Know the next steps",quality3_detail="Ask about results, care and when service may be due.",
               prep_heading="Before your service",closing_heading="Ready to get started?",
               faq3_q="How do I ask for help?",faq3_a="Share the service you need and ask about available times and pricing.",
               faq4_q="Where do you provide service?",faq4_a=p["area"]+". Check the official company site for availability.",
               faq5_q="How can I reach the company?",faq5_a="Use the contact details on the official website.",
               property_intro=p["about"])
    # Only the actual, sourced offerings are rendered. No demo credentials, owner, reviews, or invented services.
    for i in range(1,4):
        s=p["services"][i-1] if i<=len(p["services"]) else {"name":"Unused service","description":"Not shown","photo_slot":1}
        cfg[f"service{i}"]=s["name"];cfg[f"service{i}_description"]=s["description"];cfg[f"service{i}_cta"]="Request service"
        cfg[f"photo{i}_alt"]="Illustrative industry photograph, not actual company work"
    facts=p.get("facts",[])
    details=[
        (facts[0]["label"],facts[0]["detail"]) if facts else ("Company details","See official website"),
        ("Services",p["services"][0]["name"]),
        (facts[1]["label"],facts[1]["detail"]) if len(facts)>1 else ("Service questions","Ask about availability"),
        ("Service area",p["area_short"])
    ]
    for i,(title,detail) in enumerate(details,1): cfg[f"trust{i}_title"]=title;cfg[f"trust{i}_detail"]=detail
    if p.get("reference_kind") == "registry":
        cfg.update(area_intro=f"Business location: {p['area']}.",
                   services_intro=f"Start with the service you need. Ask {p['brand']} about availability.",
                   faq4_q="Can you serve my address?",faq4_a="Contact the business to confirm whether your property is within its service area.",
                   faq5_a="Confirm contact details and availability from the public business listing.")
        cfg["trust4_title"]="Business location"
    if kind=="backflow":
        cfg.update(prep2_title="Ask who sends the report",prep2_detail="Your water provider may have its own rules. Ask who will send the test results.",
                   faq1_q="What is a backflow device?",faq1_a="It helps keep water from flowing the wrong way.",faq2_q="When is a test due?",faq2_a="Check the date on your water provider's notice.")
    else:
        cfg.update(prep1_title="Know your service history",prep1_detail="If you know the last service date, have it handy.",prep2_title="Share access details",prep2_detail="Let the provider know where the tank is and if access is limited.")
    values={k:ESC(v) for k,v in cfg.items() if isinstance(v,str)}
    values.update(master.community_parts(cfg,values))
    # Reuse the master's dimensional seals and existing sequential animation without fictional proof.
    values["trust_section"]=Template((Path(__file__).parent/"trust-seals.html").read_text()).substitute(values)
    official=ESC(p["website"])
    values["footer_note"]=f'Independent design concept by HardHatz Web Design · Not the official site · Illustrative photos · <a href="{official}" rel="noopener noreferrer">Official website ↗</a>'
    facts=p.get("facts",[])
    values["verified_proof"]=""
    if facts:
        cards=''.join(f'<article class="verified-card"><h3>{ESC(f["label"])}</h3><p>{ESC(f["detail"])}</p><a href="{ESC(f["source"])}" rel="noopener noreferrer">Company source ↗</a></article>' for f in facts)
        values["verified_proof"]='<section class="section verified-proof" id="verified-proof"><div class="wrap"><div class="section-head"><div><div class="eyebrow blue">ABOUT THE COMPANY</div><h2>Local service with a purpose.</h2></div><p>Details from the company website.</p></div><div class="verified-grid">'+cards+'</div></div></section>'
    values["community_sections"]=f'<section class="section about" id="about"><div class="wrap about-grid"><div class="about-panel"><div class="eyebrow">SERVICE AREA</div><h2>{ESC(p["area_short"])}</h2><p>{ESC(p["area"])}</p><div class="coverage"><span>Ask about your address</span></div><a href="{ESC(p["area_source"])}" rel="noopener noreferrer">Service area source ↗</a></div><div class="about-copy"><div class="eyebrow blue">ABOUT {ESC(p["brand"]).upper()}</div><h2>Here to help.</h2><p>{ESC(p["about"])}</p><a href="{ESC(p["about_source"])}" rel="noopener noreferrer">Learn more on the official site ↗</a></div></div></section>'
    values.update(master.phone_parts({"community_mode":"none","verified_phone":p.get("phone")},values))
    if p.get("phone"):
        # Real business number displayed, but no call is initiated by this proposal.
        for key in ("header_phone","footer_phone"):
            values[key]=re.sub(r'<a class="([^"]+)" href="tel:[^"]+"(?: aria-label="[^"]+")?>',r'<button type="button" class="\1" data-demo-phone aria-label="Preview phone button">',values[key]).replace("</a>","</button>")
        values["call_dialog"]=f'<dialog id="phone-demo"><form method="dialog"><div class="dialog-head"><div><div class="eyebrow blue">CALL BUTTON</div><h2>{ESC(p["phone"]["display"])}</h2></div><button class="close" type="submit" aria-label="Close">×</button></div><p class="demo-alert">This is a design concept. No call was placed. For real service, use the company’s official website.</p><a class="btn outline" href="{official}">Official website ↗</a><button class="btn submit" type="submit">Close</button></form></dialog>'
    raw=(TEMPLATES/"layout.html").read_text()
    # Remove empty cards, footer links and dropdown options before substitution.
    for i in range(len(p["services"])+1,4):
        raw=re.sub(r'<article class="service-card[^"]*">(?:(?!</article>).)*?\$\{service'+str(i)+r'\}(?:(?!</article>).)*?</article>',"",raw,flags=re.S)
        raw=raw.replace('<a href="#services">${service'+str(i)+'}</a>',"").replace('<option>${service'+str(i)+'}</option>',"")
    # Use only in-house stock images; do not imply that they depict the company.
    raw=re.sub(r'class="service-photo photo-([123])"',lambda m: f'class="service-photo photo-{p["services"][int(m[1])-1].get("photo_slot",1)}"',raw)
    raw=raw.replace('<div class="eyebrow">OUR PROMISE TO YOU</div>','<div class="eyebrow">BEFORE YOUR VISIT</div>').replace('<span class="eyebrow">OUR PROMISE TO YOU</span>','<span class="eyebrow">GOOD SERVICE STARTS HERE</span>')
    raw=raw.replace("Send us a short request with your address. We'll talk about the job and set up a time.","Share the service you need and discuss scheduling with the provider.")
    raw=raw.replace("Not sure what you need? Ask us. We're happy to help.","Not sure what you need? Ask about the right service.").replace("Tell us what you need. We'll take it from there.","Start with a few details about your job.")
    raw=raw.replace("No payment needed to send your request","Preview the request form")
    raw=raw.replace('<p class="demo-alert">Sample form. We won\'t send or save your info.</p>','<p class="demo-alert">Design concept only. This form does not send or save information. Please use sample details.</p>')
    raw=raw.replace('name="name" required autocomplete="name"','name="name" required autocomplete="off"').replace('autocomplete="tel"','autocomplete="off"').replace('autocomplete="email"','autocomplete="off"').replace('autocomplete="street-address"','autocomplete="off"')
    raw=raw.replace('<div class="service-grid">',f'<div class="service-grid hh-count-{len(p["services"])}">')
    markup=Template(raw).substitute(values)
    # A regulator/directory listing is evidence of a business, not its official website.
    if p.get("reference_kind") == "registry":
        for a,b in (
            ("Official website ↗","Source listing ↗"),
            ("Learn more on the official site ↗","Business listing ↗"),
            ("Details from the company website.","Details from public business records."),
            ("For real service, use the company’s official website.","For real service, confirm contact details from the public business listing."),
            ("Use the contact details on the official website.","Confirm the business contact details and availability."),
            ("Check the official company site for availability.","Ask the company to confirm coverage and availability."),
            ("Service area: ","Business location: "),
            ("See official website","See business listing"),
            (">Service area</a>",">Business location</a>"),
            ("SERVICE AREA</div>","BUSINESS LOCATION</div>"),
            ("Service area source ↗","Location source ↗"),
        ): markup=markup.replace(a,b)
    # Original typography and layout, independently branded monogram instead of a copied trademark.
    words=re.findall(r"[A-Za-z0-9]+",p["brand"])
    # Text-only concept marks: retain distinctive real acronyms, not third-party graphics.
    first=words[0] if words else ""
    initials=first.upper() if 2<=len(first)<=4 and (first.isupper() or any(c.isdigit() for c in first)) else "".join(w[0].upper() for w in words[:2])
    if not initials: initials="HH"
    markup=re.sub(r'(<span class="brand-symbol"[^>]*>)<svg.*?</svg></span>',lambda m:m[1]+f'<span class="hh-initials">{ESC(initials)}</span></span>',markup,flags=re.S)
    category=p.get("brand_style",{}).get("category","sans")
    portrait=p.get("owner_portrait")
    owner_attrs=""
    if portrait:
        owner_attrs=f' data-hh-owner-approved="true" data-hh-owner-name="{ESC(portrait["name"])}" data-hh-owner-portrait="{ESC(portrait["filename"])}"'
    markup=markup.replace('<body>',f'<body class="hh-prospect hh-brand-{category}"{owner_attrs}>')
    markup=markup.replace('<div class="wrap nav">','<div class="hh-concept-note"><span>Independent concept by HardHatz · Not the official site</span><a href="'+official+'" rel="noopener noreferrer">Official site ↗</a></div><div class="wrap nav">',1)
    if p.get("reference_kind") == "registry":
        markup=markup.replace(">Official site ↗</a>"," >Source listing ↗</a>")
    # Share master assets rather than duplicate photos and CSS for every prospect.
    rel=f"../../templates/{kind}/"
    markup=markup.replace('href="styles.css?',f'href="{rel}styles.css?').replace('src="script.js?',f'src="{rel}script.js?').replace('src="assets/hero.webp"',f'src="{rel}assets/hero.webp"')
    markup=re.sub(r'(src="[^"]*/script\.js\?v=[^"]+)"',r'\1-portrait-4"',markup)
    if p.get("brand_palette"):
        bp=p["brand_palette"];css=(TEMPLATES/kind/"styles.css").read_text()
        theme=brand_theme.theme_vars(css,bp["primary"],bp.get("secondary"))
        markup=markup.replace(f'href="{rel}styles.css?',f'href="{rel}brand-styles.css?')
        markup=markup.replace("</head>",f"<style>{theme}</style>\n</head>")
        markup=markup.replace('content="#142e28"',f'content="{brand_theme.remap("142e28",bp["primary"])}"',1)
    markup=markup.replace("</head>",'<meta http-equiv="Content-Security-Policy" content="connect-src \'none\'; form-action \'none\'; base-uri \'none\'"><link rel="stylesheet" href="../proposal.css?v=6">\n</head>')
    markup=markup.replace('aria-label="Read sample customer reviews"', 'aria-label="Customer reviews"')
    forbidden=("Clearline","Ironfield","Maple Crossing","555-0142","555-0176","Daniel Mercer","Elena Morales","Unused service","tel:")
    if any(x.lower() in markup.lower() for x in forbidden): raise ValueError("Unsafe or placeholder content in proposal")
    if markup.count('class="service-card')!=len(p["services"]): raise ValueError("Service card count differs")
    if "noindex,nofollow" not in markup or "Not the official site" not in markup: raise ValueError("Missing draft protections")
    if kind=="backflow": markup=backflow_media.apply_home(markup,p["brand"])
    markup=service_phone.apply(markup)
    return seo_pages.generate(markup)["index.html"]

def run(batch, out, report):
    profiles=json.loads(batch.read_text())
    if not isinstance(profiles,list) or not profiles: raise ValueError("Batch must be a nonempty list")
    seen=set(); rendered=[]; failures=[]
    for p in profiles:
        try:
            if p["prospect_id"] in seen or p["preview_id"] in seen: raise ValueError("Duplicate ID")
            markup=render(p)
            if p.get("owner_portrait"):
                asset=out/p["preview_id"]/p["owner_portrait"]["filename"]
                if not asset.is_file() or asset.is_symlink():
                    raise ValueError("Approved owner portrait must be placed in its own preview folder first")
            seen.update((p["prospect_id"],p["preview_id"]))
            rendered.append((p,markup))
        except (ValueError,KeyError,TypeError) as e: failures.append(f"{p.get('prospect_id','unknown')}: {e}")
    if failures: raise ValueError("Batch rejected before writing:\n"+"\n".join(failures))
    if any(p.get("brand_palette") for p,_ in rendered):brand_theme.prepare_styles(TEMPLATES)
    for p,markup in rendered:
        folder=out/p["preview_id"]
        folder.mkdir(parents=True,exist_ok=True)
        seo_pages.write(markup,folder)
    report.parent.mkdir(parents=True,exist_ok=True)
    with report.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=["prospect_id","company","current_website","preview_url","checked_on","status"])
        writer.writeheader()
        for p,_ in rendered: writer.writerow(dict(prospect_id=p["prospect_id"],company=p["brand"],current_website=p["website"],preview_url=BASE_URL+p["preview_id"]+"/",checked_on=p["checked_on"],status="GENERATED - review before outreach"))
    print(f"Generated {len(rendered)} independent proposals; report: {report}")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch",type=Path)
    parser.add_argument("--out",type=Path,default=ROOT/"assets/previews")
    parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args()
    run(args.batch,args.out,args.report)


