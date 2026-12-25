#!/usr/bin/env python3
"""Build a reusable A-A-inspired service website from an editable JSON profile."""
import argparse, html, json, shutil, re
from pathlib import Path
from string import Template
from urllib.parse import urlsplit
import seo_pages
import backflow_media
import service_phone
ROOT=Path(__file__).resolve().parent
def proof_section(cfg):
    def esc(v): return html.escape(str(v), quote=True)
    def link(url):
        parsed=urlsplit(url)
        if parsed.scheme not in ("https","http") or not parsed.netloc:
            raise ValueError("Verified proof requires an HTTP(S) source URL")
        return f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">View source ↗</a>'
    cards=[]
    for item in cfg.get("verified_credentials",[]):
        cards.append(f'<article class="verified-card"><h3>{esc(item["label"])}</h3><p>{esc(item["detail"])}</p>{link(item["source_url"])}</article>')
    for item in cfg.get("verified_reviews",[]):
        cards.append(f'<article class="verified-card"><blockquote>{esc(item["excerpt"])}</blockquote><p>{esc(item["attribution"])}</p>{link(item["source_url"])}</article>')
    if not cards: return ""
    return '<section class="section verified-proof" id="verified-proof"><div class="wrap"><div class="section-head"><div><div class="eyebrow blue">CUSTOMER CONFIDENCE</div><h2>Proof you can check</h2></div><p>See where these details come from.</p></div><div class="verified-grid">'+''.join(cards)+'</div></div></section>'

def community_parts(cfg, values):
    mode=cfg.get("community_mode","none")
    if mode not in ("none","demo"): raise ValueError("Unknown community mode")
    if mode=="demo":
        demo_brands={"backflow":"Clearline","septic":"Ironfield"}
        if cfg["brand"]!=demo_brands.get(cfg["template"]):
            raise ValueError("Fictional trust facts are for the master demo only. Set community_mode to none before adapting a real company.")
        return {
            "footer_note":"HardHatz Web Design · Fictional business &amp; reviews · Sample photos",
            "hero_area":"SERVING "+values["town1"].upper()+" &amp; NEARBY COMMUNITIES",
            "review_nav":'<a href="#reviews">Reviews</a>',
            "service_area_href":"#local",
            "loader_proof":f'<div class="site-loader-proof"><span class="site-loader-trust">Trusted by {values["town1"]} neighbors</span><span class="site-loader-stars">★★★★★</span><span class="site-loader-rating"><strong>{values["rating"]} / 5</strong> · {values["review_count"]} sample reviews</span></div>',
            "hero_review":f'<a class="hero-review-widget" href="#reviews" aria-label="Read sample customer reviews: {values["rating"]} out of 5, {values["review_count"]} sample reviews"><span class="hero-review-summary"><span class="hero-rating-stars" aria-hidden="true">★★★★★</span><span class="hero-rating-text"><strong>{values["rating"]}</strong> <span>· {values["review_count"]} sample reviews</span></span></span><span class="hero-review-action">Read reviews <span class="hero-review-arrow" aria-hidden="true">↓</span></span></a>',
            "trust_section":Template((ROOT/"community-badges.html").read_text()).substitute(values),
            "community_sections":Template((ROOT/"community.html").read_text()).substitute(values),
        }
    return {
        "footer_note":"Independent redesign concept · HardHatz Web Design",
        "hero_area":values["area_upper"],
        "service_area_href":"#about",
        "loader_proof":"",
        "review_nav":'<a href="#verified-proof">Reviews</a>' if cfg.get("verified_reviews") else "",
        "hero_review":'<a class="hero-review-widget" href="#verified-proof"><span class="hero-review-summary"><span class="hero-rating-stars" aria-hidden="true">✓</span><span class="hero-rating-text"><strong>Customer reviews</strong></span></span><span class="hero-review-action">Read reviews <span class="hero-review-arrow" aria-hidden="true">↓</span></span></a>' if cfg.get("verified_reviews") else "",
        "trust_section":Template((ROOT/"trust-default.html").read_text()).substitute(values),
        "community_sections":Template((ROOT/"about-default.html").read_text()).substitute(values),
    }

def phone_parts(cfg, values):
    icon="<svg class=\"call-icon\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.9\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M6.6 3.5 9.8 7a1.1 1.1 0 0 1 .1 1.5L8.2 10c1.3 2.5 3.1 4.3 5.7 5.6l1.6-1.6a1.1 1.1 0 0 1 1.5.1l3.5 3.2a1.2 1.2 0 0 1 .1 1.7l-1.5 1.6c-1.6 1.6-7.4-.5-11.2-4.4S1.9 6.5 3.5 4.9L5 3.4a1.2 1.2 0 0 1 1.6.1Z\"/></svg>"
    if cfg.get("community_mode")=="demo":
        number=cfg.get("demo_phone","")
        if not re.fullmatch(r"\(\d{3}\) 555-01\d{2}",number):
            raise ValueError("Demo phone must use a reserved fictional 555-01xx number")
        n=html.escape(number,quote=True)
        return {
            "header_phone":f'<button type="button" class="header-phone" data-demo-phone aria-label="Call {n}, demonstration number">{icon}<span><span class="call-word">Call </span>{n}</span></button>',
            "footer_phone":f'<button type="button" class="footer-phone" data-demo-phone aria-label="Call {n}, demonstration number">{icon}<span>{n}</span></button>',
            "call_dialog":f'<dialog id="phone-demo" aria-labelledby="phone-demo-title"><form method="dialog"><div class="dialog-head"><div><div class="eyebrow blue">PHONE SERVICE</div><h2 id="phone-demo-title">Call {n}</h2></div><button class="close" type="submit" aria-label="Close">×</button></div><p class="demo-alert">This is a sample phone number. No call was made.</p><button class="btn submit" type="submit">Close</button></form></dialog>',
        }
    phone=cfg.get("verified_phone")
    if not phone:
        return {"header_phone":"","footer_phone":"","call_dialog":""}
    raw=phone["tel"]
    if not re.fullmatch(r"\+[1-9]\d{6,14}",raw):
        raise ValueError("verified_phone.tel must be a valid international-format number")
    source=urlsplit(phone["source_url"])
    if source.scheme not in ("http","https") or not source.netloc: raise ValueError("verified_phone needs a source URL")
    n=html.escape(phone["display"],quote=True)
    tel=html.escape(raw,quote=True)
    return {
        "header_phone":f'<a class="header-phone" href="tel:{tel}" aria-label="Call {n}">{icon}<span><span class="call-word">Call </span>{n}</span></a>',
        "footer_phone":f'<a class="footer-phone" href="tel:{tel}">{icon}<span>{n}</span></a>',
        "call_dialog":"",
    }

def build(config_path, output):
    cfg=json.loads(config_path.read_text())
    kind=cfg["template"]
    if kind not in ("backflow","septic"): raise ValueError("Unknown template")
    master=ROOT/kind
    cfg["brand_upper"]=cfg["brand"].upper()
    cfg["descriptor_upper"]=cfg["descriptor"].upper()
    values={k:html.escape(v,quote=True) for k,v in cfg.items() if isinstance(v,str)}
    values["verified_proof"]=proof_section(cfg)
    values.update(community_parts(cfg, values))
    values.update(phone_parts(cfg, values))
    markup=Template((ROOT/"layout.html").read_text()).substitute(values)
    if kind=="backflow": markup=backflow_media.apply_home(markup,cfg["brand"],master=True)
    markup=service_phone.apply(markup)
    output.parent.mkdir(parents=True,exist_ok=True)
    seo_pages.write(markup,output.parent)
    files=["styles.css","script.js","assets/hero.webp","assets/service-photos.webp","assets/community.webp"]
    if kind=="backflow": files.extend("assets/service-photo-"+str(i)+".webp" for i in range(5,13))
    for file in files:
        source=master/file
        target=output.parent/file
        if source.resolve()!=target.resolve() and not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--config",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.config:
        if args.output is None: parser.error("--output required with --config")
        build(args.config,args.output)
    else:
        for kind in ("backflow","septic"):
            build(ROOT/kind/"business.json",ROOT/kind/"index.html")
