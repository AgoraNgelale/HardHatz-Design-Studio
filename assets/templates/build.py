#!/usr/bin/env python3
"""Build a reusable A-A-inspired service website from an editable JSON profile."""
import argparse, html, json, shutil
from pathlib import Path
from string import Template
from urllib.parse import urlsplit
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
    return '<section class="section verified-proof" id="verified-proof"><div class="wrap"><div class="section-head"><div><div class="eyebrow blue">CUSTOMER CONFIDENCE</div><h2>Credentials &amp; customer feedback</h2></div><p>Source-linked information to help you make an informed choice.</p></div><div class="verified-grid">'+''.join(cards)+'</div></div></section>'

def community_parts(cfg, values):
    mode=cfg.get("community_mode","none")
    if mode not in ("none","demo"): raise ValueError("Unknown community mode")
    if mode=="demo":
        demo_brands={"backflow":"Clearline","septic":"Ironfield"}
        if cfg["brand"]!=demo_brands.get(cfg["template"]):
            raise ValueError("Fictional trust facts are for the master demo only. Set community_mode to none before adapting a real company.")
        return {
            "footer_note":"HardHatz Web Design · Fictional business details &amp; reviews · Illustrative photos",
            "hero_area":"SERVING "+values["town1"].upper()+" &amp; NEARBY COMMUNITIES",
            "review_nav":'<a href="#reviews">Reviews</a>',
            "hero_review":f'<a class="hero-review-widget" href="#reviews" aria-label="Read sample customer reviews: {values["rating"]} out of 5, {values["review_count"]} sample reviews"><span class="hero-review-summary"><span class="hero-rating-stars" aria-hidden="true">★★★★★</span><span class="hero-rating-text"><strong>{values["rating"]}</strong> <span>· {values["review_count"]} sample reviews</span></span></span><span class="hero-review-action">Read reviews <span class="hero-review-arrow" aria-hidden="true">↓</span></span></a>',
            "trust_section":Template((ROOT/"community-badges.html").read_text()).substitute(values),
            "community_sections":Template((ROOT/"community.html").read_text()).substitute(values),
        }
    return {
        "footer_note":"Independent redesign concept · HardHatz Web Design",
        "hero_area":values["area_upper"],
        "review_nav":'<a href="#verified-proof">Reviews</a>' if cfg.get("verified_reviews") else "",
        "hero_review":'<a class="hero-review-widget" href="#verified-proof"><span class="hero-review-summary"><span class="hero-rating-stars" aria-hidden="true">✓</span><span class="hero-rating-text"><strong>Customer reviews</strong></span></span><span class="hero-review-action">Read reviews <span class="hero-review-arrow" aria-hidden="true">↓</span></span></a>' if cfg.get("verified_reviews") else "",
        "trust_section":Template((ROOT/"trust-default.html").read_text()).substitute(values),
        "community_sections":Template((ROOT/"about-default.html").read_text()).substitute(values),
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
    markup=Template((ROOT/"layout.html").read_text()).substitute(values)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(markup,encoding="utf-8")
    for file in ("styles.css","script.js","assets/hero.webp","assets/service-photos.webp","assets/community.webp"):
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
