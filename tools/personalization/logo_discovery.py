#!/usr/bin/env python3
"""Extract logo references from legally accessible HTML, including SVG, lazy and text logos.
Never substitutes a gallery/photo/banner for an actual logo; all candidates require review.
"""
import base64, hashlib, html as stdhtml, io, json, re, shutil, subprocess, tempfile, urllib.parse, xml.etree.ElementTree as ET
from pathlib import Path
from lxml import html
import brand_audit as ba

LOGO=re.compile(r"logo|wordmark|brandmark|site[-_ ]?title|site[-_ ]?brand|header[-_ ]?brand|branding",re.I)
HEADER=re.compile(r"header|masthead|navbar|site[-_ ]?branding|site[-_ ]?title",re.I)
NO=re.compile(r"avatar|gravatar|payment|credit.card|facebook|instagram|youtube|linkedin|yelp|bbb|review[-_ ]?star|rating[-_ ]?star|favicon|hamburger|menu[-_ ]?icon|spinner|submit-spin|tracking|pixel|nafed|amerex|kidde|orfed|association-logo|industry-association",re.I)
COMMON={"the","and","company","inc","llc","service","services","septic","backflow","testing","plumbing","pumping","incorporated","co"}
def distinct(text):
    return set(re.findall(r"[a-z0-9]{2,}",text.lower()))-COMMON
def overlap(name,attr):
    tokens=distinct(name)
    # Support plural possessives and merged URL filenames without inferring identity from a lone generic word.
    a=re.sub(r"[^a-z0-9]","",attr.lower())
    return sum(t in a for t in tokens)/max(len(tokens),1)
def descriptor(el):
    return " ".join(el.get(k,"") for k in ("id","class","alt","title","aria-label","role","data-testid","data-hook","data-aid","data-image-name"))
def context(el):
    return " ".join(descriptor(a)+" "+str(a.tag) for a in list(el.iterancestors())[:7] if isinstance(a.tag,str))
def srcset_urls(value):
    # URLs can contain commas (e.g. Wix transforms); descriptors, not commas alone, delimit entries.
    out=[]
    for m in re.finditer(r"(\S+)\s+(\d+(?:\.\d+)?)([wx])\s*(?:,|$)",value or ""):
        url=m[1].lstrip(",");amount=float(m[2]);width=amount if m[3]=="w" else amount*500
        if width<=2400:out.append((width,url))
    return [u for _,u in sorted(out,reverse=True)]
def get_image_sources(el):
    options=[]
    for key in ("srcset","data-srcset","data-lazy-srcset"):
        options+=srcset_urls(el.get(key,""))[:2]
    for key in ("data-original","data-lazy-src","data-src","data-image","data-full","data-original-src","src"):
        if el.get(key):options.append(el.get(key))
    # Include advertised <picture><source> variants; do not guess direct CDN URLs.
    pictures=el.xpath("ancestor::picture[1]")
    if pictures:
        for src in pictures[0].xpath(".//source"):
            options=srcset_urls(src.get("srcset",""))[:1]+options
    return list(dict.fromkeys(options))[:5]
def safe_svg_bytes(raw):
    """Reject executable or externally referenced vector content; retain the original safe SVG."""
    if len(raw)>1_000_000 or re.search(br"<!DOCTYPE|<!ENTITY",raw,re.I):return None
    try:root=ET.fromstring(raw)
    except ET.ParseError:return None
    if root.tag.split("}")[-1]!="svg":return None
    prohibited={"script","foreignObject","iframe","object","embed","audio","video","image"}
    for n in root.iter():
        if n.tag.split("}")[-1] in prohibited:return None
        for k,v in n.attrib.items():
            name=k.split("}")[-1].lower()
            if name.startswith("on") or name=="src":return None
            if name=="href" and not v.startswith("#"):return None
            if "url(" in v.lower() and re.search(r"url\(\s*['\"]?(?!#)[^)]",v,re.I):return None
        if n.tag.split("}")[-1]=="style" and n.text and re.search(r"@import|url\(\s*['\"]?(?!#)[^)]",n.text,re.I):return None
    return raw
def render_svg(raw,width=500):
    """Render only a self-contained, vetted SVG on the local machine for review/OCR."""
    from PIL import Image
    clean=safe_svg_bytes(raw)
    if clean is None or not shutil.which("inkscape"):return None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);source=p/"asset.svg";target=p/"preview.png";source.write_bytes(clean)
            subprocess.run(["inkscape",str(source),"--export-type=png",f"--export-width={int(width)}",f"--export-filename={target}"],capture_output=True,timeout=15,check=True)
            return Image.open(target).convert("RGBA").copy()
    except (OSError,subprocess.SubprocessError,ValueError):return None

def data_asset(src):
    m=re.fullmatch(r"data:(image/(?:png|jpeg|webp|gif|svg\+xml));?(base64)?,(.*)",src,re.I|re.S)
    if not m:return None,None
    ctype=m[1].lower()
    try:raw=base64.b64decode(m[3],validate=True) if m[2] else urllib.parse.unquote_to_bytes(m[3])
    except Exception:return None,None
    if not raw or len(raw)>1_000_000:return None,None
    if ctype=="image/svg+xml" and safe_svg_bytes(raw) is None:return None,None
    return raw,ctype
def clean_url(base,url):
    return ba.clean_url(base,url)
def detect(markup,base,brand):
    doc=html.fromstring(markup);candidates={};embedded={};textmarks=[]
    def add(url,score,evidence,raw=None,ctype=None):
        if raw is not None:
            identity="embedded:"+hashlib.sha256(raw).hexdigest()
            embedded[identity]={"bytes":raw,"media_type":ctype}
        elif url and url.startswith("data:"):
            raw,ctype=data_asset(url)
            if raw is None:return
            return add(None,score,evidence+"; embedded asset",raw,ctype)
        else:
            identity=clean_url(base,url)
            if not identity or NO.search(identity):return
        if identity not in candidates or score>candidates[identity]["score"]:
            candidates[identity]={"url":identity,"score":min(100,score),"evidence":evidence,"source_page":base,
                "kind":"embedded" if identity.startswith("embedded:") else "remote"}
    # Organization logo structured data.
    parser=ba.Page();parser.feed(markup.decode("utf-8","replace") if isinstance(markup,bytes) else markup)
    for x in parser.jsonld:
        try:
            for u in ba.logo_urls(json.loads(x)):add(u,100,"structured logo")
        except (ValueError,TypeError):pass
    for i,el in enumerate(doc.xpath('//img')[:50]):
        attrs=descriptor(el);anc=context(el)
        if NO.search(attrs):continue
        sources=get_image_sources(el)
        if not sources:continue
        joined=attrs+" "+" ".join(sources[:2]);head=bool(HEADER.search(anc))
        direct=bool(LOGO.search(joined));parent_logo=bool(LOGO.search(anc));name=overlap(brand,joined)
        score=(60 if direct else 0)+(38 if parent_logo else 0)+(20 if head else 0)+int(name*28)+(7 if i<2 else 0)
        if score<40:continue
        why=("header " if head else "")+("logo " if direct or parent_logo else "")+"image"
        if name:why+="; company-name match"
        # Candidate largest *advertised* variant and one baseline source.
        for j,u in enumerate(sources[:2]):add(u,score-j*3,why+("; advertised high-resolution variant" if el.get("srcset") and j==0 else ""))
    # Background images and explicit SVGs inside branding/header elements.
    for el in doc.xpath('//*[@style or @data-image-info or @data-bg or @data-background-image]')[:500]:
        attrs=descriptor(el);anc=context(el)
        if NO.search(attrs) or not (LOGO.search(attrs) or (HEADER.search(anc) and LOGO.search(anc))):continue
        for u in re.findall(r"url\(\s*['\"]?(.*?)['\"]?\s*\)",el.get("style",""),re.I):
            add(u,85,"brand element CSS background image")
        for key in ("data-bg","data-background-image"):
            if el.get(key):add(el.get(key),83,"brand background attribute")
        # Builders embed a JSON object with an explicit URL; avoid reconstructing vendor transforms.
        if el.get("data-image-info"):
            try:
                info=json.loads(el.get("data-image-info"))
                def walk(v):
                    if isinstance(v,dict):
                        for k,x in v.items():
                            if k in ("url","src","sourceUrl","imageUrl") and isinstance(x,str) and x.startswith(("https:","http:","/","data:image/")):add(x,80,"brand image metadata")
                            elif isinstance(x,(dict,list)):walk(x)
                    elif isinstance(v,list):
                        for x in v:walk(x)
                walk(info)
            except (ValueError,TypeError):pass
    for el in doc.xpath('//*[local-name()="svg"]')[:150]:
        attrs=descriptor(el);anc=context(el)
        if NO.search(attrs):continue
        explicit=LOGO.search(attrs+" "+anc)
        name=overlap(brand,attrs+" "+' '.join(el.xpath('.//*[local-name()="title"]/text()')))
        if not (explicit or (HEADER.search(anc) and name>=.5)):continue
        copy=html.tostring(el,encoding="unicode",method="xml",with_tail=False)
        if "xmlns=" not in copy.split(">",1)[0]:copy=copy.replace("<svg","<svg xmlns=\"http://www.w3.org/2000/svg\"",1)
        raw=safe_svg_bytes(copy.encode())
        if raw:add(None,95 if explicit else 65,"inline SVG in branding element",raw,"image/svg+xml")
    for node in doc.xpath('//style'):
        css=node.text or ""
        for m in re.finditer(r"([^{}]+)\{([^{}]+)\}",css):
            if not LOGO.search(m[1]) or NO.search(m[1]):continue
            for u in re.findall(r"background(?:-image)?\s*:[^;}]*?url\(\s*['\"]?(.*?)['\"]?\s*\)",m[2],re.I):
                add(u,72,"logo-selector background image")
    # Actual text wordmarks: use company-name match and a brand identifier.
    for el in doc.xpath('//*[self::a or self::h1 or self::span or self::div]')[:5000]:
        attrs=descriptor(el)
        if not LOGO.search(attrs) or NO.search(attrs):continue
        if el.xpath('.//img | .//*[local-name()="svg"]'):continue
        title=" ".join(" ".join(el.itertext()).split())
        # Responsive builders often duplicate desktop/mobile brand-title elements.
        words=title.split()
        for n in range(1,len(words)//2+1):
            if len(words)%n==0 and words==words[:n]*(len(words)//n):
                title=" ".join(words[:n]);break
        repeat=re.fullmatch(r"(.{2,70}?)(?:\1){1,}",title,re.I)
        if repeat:title=repeat[1]
        if not title or len(title)>100 or overlap(brand,title)<.75:continue
        if not (HEADER.search(context(el)+" "+attrs) or re.search(r"site[-_ ]?title|wordmark",attrs,re.I)):continue
        style=el.get("style","");font=re.search(r"font-family\s*:\s*([^;]+)",style,re.I)
        record={"text":title,"font_family_declared":font[1].strip() if font else None,"source_page":base,
             "evidence":"text wordmark in branding element","status":"text_wordmark_candidate"}
        if not any(r["text"].casefold()==title.casefold() for r in textmarks):textmarks.append(record)
    ordered=sorted(candidates.values(),key=lambda c:-c["score"])[:10]
    return ordered,embedded,textmarks
