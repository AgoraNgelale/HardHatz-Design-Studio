#!/usr/bin/env python3
"""Read public website branding candidates into a private review report. No asset publishing."""
import argparse, collections, colorsys, concurrent.futures, io, ipaddress, json, re, socket, urllib.request, urllib.error, urllib.parse, urllib.robotparser
from pathlib import Path
from html.parser import HTMLParser

AGENT="HardHatzBrandAudit/1.0 (public brand asset discovery)"
MAX_BYTES=2_500_000
def safe(url):
    u=urllib.parse.urlsplit(url)
    if u.scheme not in ("http","https") or not u.hostname or u.username or u.password:
        raise ValueError("Public HTTP(S) URL required")
    host=u.hostname.lower()
    if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}",host) or host.endswith((".local",".internal",".localhost")):
        raise ValueError("Only public DNS domain names are accepted")
    # In proxy-managed environments DNS resolution may be performed by the proxy.
    # Never bypass it. Where local DNS is available, additionally reject private addresses.
    try: infos=socket.getaddrinfo(host,None)
    except socket.gaierror: infos=[]
    for info in infos:
        if not ipaddress.ip_address(info[4][0]).is_global: raise ValueError("Non-public host")
    return url

class PublicRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe(newurl);return super().redirect_request(req,fp,code,msg,headers,newurl)
opener=urllib.request.build_opener(PublicRedirect())

def fetch(url,accept="*/*"):
    safe(url)
    req=urllib.request.Request(url,headers={"User-Agent":AGENT,"Accept":accept})
    with opener.open(req,timeout=10) as r:
        content=r.read(MAX_BYTES+1)
        if len(content)>MAX_BYTES: raise ValueError("Response exceeds size limit")
        return content,r.geturl(),r.headers.get_content_type()

def robots_decision(url):
    p=urllib.parse.urlsplit(url);robots=urllib.parse.urlunsplit((p.scheme,p.netloc,"/robots.txt","",""))
    try:
        data,_,_=fetch(robots,"text/plain")
    except urllib.error.HTTPError as e:
        if e.code in (404,410):return True,"robots absent (HTTP "+str(e.code)+")"
        return False,"robots HTTP "+str(e.code)
    except (urllib.error.URLError,TimeoutError,OSError) as e:
        return False,"robots connection failure: "+type(e).__name__
    except Exception as e:return False,"robots unavailable: "+type(e).__name__
    rp=urllib.robotparser.RobotFileParser();rp.parse(data.decode("utf-8","replace").splitlines())
    permitted=rp.can_fetch("HardHatzBrandAudit",url)
    return permitted,"robots permitted" if permitted else "robots disallows automated brand audit"
def robots_allowed(url):
    return robots_decision(url)[0]

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.images=[];self.styles=[];self.style_urls=[];self.theme=[];self.jsonld=[];self.capture=None;self.header=0;self.icons=[];self.title=[];self.in_title=False
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if tag=="title":self.in_title=True
        if tag in ("header","nav"):self.header+=1
        if tag=="style":self.capture="style"
        if tag=="script" and d.get("type")=="application/ld+json":self.capture="json"
        if tag=="link":
            rel=d.get("rel","").lower()
            if "stylesheet" in rel and d.get("href"):self.style_urls.append(d["href"])
            if "icon" in rel and d.get("href"):self.icons.append(d["href"])
        if tag=="meta" and d.get("name","").lower()=="theme-color":self.theme.append(d.get("content",""))
        if tag=="img":
            self.images.append((dict(d),self.header>0))
        if d.get("style"):self.styles.append(d["style"])
    def handle_endtag(self,tag):
        if tag=="title":self.in_title=False
        if tag in ("header","nav"):self.header=max(0,self.header-1)
        if tag in ("style","script"):self.capture=None
    def handle_data(self,data):
        if self.in_title:self.title.append(data)
        if self.capture=="style":self.styles.append(data)
        if self.capture=="json":self.jsonld.append(data)

def logo_urls(obj):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k.lower()=="logo":
                if isinstance(v,str):yield v
                if isinstance(v,dict):
                    for a in ("url","contentUrl"):
                        if isinstance(v.get(a),str):yield v[a]
            if isinstance(v,(dict,list)):yield from logo_urls(v)
    elif isinstance(obj,list):
        for v in obj:yield from logo_urls(v)

def clean_url(base,src):
    if not isinstance(src,str) or not src.strip() or src.startswith(("data:","blob:","#")):return None
    url=urllib.parse.urljoin(base,src.strip());p=urllib.parse.urlsplit(url)
    return url if p.scheme in ("http","https") and p.hostname else None

def candidates(page,base,brand):
    ranked={}
    def add(src,score,why):
        url=clean_url(base,src)
        if url and score>ranked.get(url,(0,""))[0]:ranked[url]=(score,why)
    for x in page.jsonld:
        try:
            for url in logo_urls(json.loads(x)):add(url,100,"structured organization logo")
        except (ValueError,TypeError):pass
    words=[w for w in re.findall(r"[a-z0-9]+",brand.lower()) if len(w)>2 and w not in ("backflow","testing","septic","services","service","pumping","llc")]
    for index,(d,head) in enumerate(page.images):
        name=" ".join(str(d.get(k,"")) for k in ("alt","title","class","id","src","data-src","data-image")).lower()
        # Never pick recognizable payment, social, certification or unrelated partner badges.
        if re.search(r"\b(visa|mastercard|bbb|facebook|instagram|youtube|linkedin|amex|yelp|google|credit card|sponsor)\b",name):continue
        score=0
        if re.search(r"logo|wordmark|brandmark|site[-_ ]?title",name):score+=65
        if words and any(re.search(r"\b"+re.escape(w)+r"\b",name) for w in words):score+=25
        if head:score+=15
        if index<3:score+=8
        if score<50 and index==0 and words and any(w in name for w in words):score=52
        if score<50:continue
        src=d.get("data-src") or d.get("data-image") or d.get("src")
        if not src and d.get("srcset"):src=d["srcset"].split(",")[0].strip().split()[0]
        add(src,score,"header/image label")
    if not ranked and page.images:
        d,_=page.images[0]
        add(d.get("data-src") or d.get("src"),25,"first image candidate — manual review required")
    return [{"url":u,"score":score,"evidence":why} for u,(score,why) in sorted(ranked.items(),key=lambda i:-i[1][0])[:5]]

HEX=re.compile(r"(?<![\w#])#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![\w])")
RGB=re.compile(r"rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})(?:\s*[,/]\s*([.\d]+))?\s*\)",re.I)
def normalize(raw):
    x=raw.lstrip("#")
    if len(x)==3:x="".join(c*2 for c in x)
    if len(x)==4:x="".join(c*2 for c in x)
    if len(x)==8:
        if int(x[6:],16)<170:return None
        x=x[:6]
    if len(x)!=6:return None
    return "#"+x.upper()
def raw_colors(text):
    for m in HEX.finditer(text):
        x=normalize(m[1])
        if x:yield x
    for m in RGB.finditer(text):
        vals=[int(x) for x in m.groups()[:3]]
        if any(n>255 for n in vals) or (m[4] and float(m[4])<.65):continue
        yield "#"+"".join(f"{v:02X}" for v in vals)
def hsv(hexcode):
    r,g,b=(int(hexcode[i:i+2],16)/255 for i in (1,3,5));return colorsys.rgb_to_hsv(r,g,b)
def useful(hexcode):
    h,s,v=hsv(hexcode)
    return s>=.22 and .16<=v<=1 and not (v<.25 and s<.4)
def palette(scores,limit=5):
    selected=[]
    for col,count in sorted(scores.items(),key=lambda x:-x[1]):
        if not useful(col):continue
        h,s,v=hsv(col)
        if any(min(abs(h-hsv(o["hex"])[0]),1-abs(h-hsv(o["hex"])[0]))<.05 for o in selected):continue
        selected.append({"hex":col,"score":round(count,2)})
        if len(selected)>=limit:break
    return selected
def logo_colors(data,ctype):
    if ctype=="image/svg+xml" or data.lstrip().startswith(b"<svg"):
        text=data.decode("utf-8","replace")
        return palette(collections.Counter(raw_colors(text)))
    try:
        from PIL import Image
        img=Image.open(io.BytesIO(data));img.thumbnail((256,256));img=img.convert("RGBA")
        # Drop transparent pixels and light/dark neutral backgrounds; keep dominant saturated ink.
        pix=collections.Counter()
        for r,g,b,a in img.getdata():
            if a<180:continue
            q=[min(255,round(x/12)*12) for x in (r,g,b)];c="#"+''.join(f"{x:02X}" for x in q)
            if useful(c):pix[c]+=1
        return palette(pix)
    except Exception:return []

def wix_theme(text):
    # Wix uses numeric RGB-triplet palette settings rather than literal hex.
    colors={}
    for m in re.finditer(r"--color_(\d+)\s*:\s*(\d{1,3}),\s*(\d{1,3}),\s*(\d{1,3})(?!\d)",text):
        n,*rgb=m.groups();values=list(map(int,rgb))
        if max(values)<=255:colors[n]="#"+''.join(f"{v:02X}" for v in values)
    out={}
    for label in ("action","fill-accent-1","fill-accent-2","fill-accent-3"):
        m=re.search(r"--wst-color-"+label+r"\s*:\s*rgb\(var\(--color_(\d+)\)\)",text)
        if m and m[1] in colors:out[label]=colors[m[1]]
    return out

def audit(profile):
    out={"prospect_id":profile["prospect_id"],"brand":profile["brand"],"website":profile["website"],"status":"review_required","logo_candidates":[],"logo_palette":[],"page_palette":[],"color_sources":[]}
    try:
        allowed,reason=robots_decision(profile["website"])
        out["robots_result"]=reason
        if not allowed:raise ValueError(reason)
        data,base,ctype=fetch(profile["website"],"text/html,application/xhtml+xml")
        if ctype not in ("text/html","application/xhtml+xml"):raise ValueError("Homepage is not HTML")
        page=Page();decoded=data.decode("utf-8","replace");page.feed(decoded);out["site_theme"]=wix_theme(decoded)
        out["website"]=base;out["logo_candidates"]=candidates(page,base,profile["brand"])
        stop={"backflow","testing","septic","service","services","pumping","plumbing","llc","inc","co","company","the","and"}
        words=[w for w in re.findall(r"[a-z0-9]+",profile["brand"].lower()) if len(w)>=3 and w not in stop]
        title=" ".join(page.title).lower()
        out["identity_match"]=bool(words and all(w in title for w in words))
        # Enhanced detector covers inline SVG, lazy-loaded images and text logos.
        try:
            import logo_discovery as ld
            advanced,embedded,_=ld.detect(data,base,profile["brand"])
            if advanced and advanced[0]["score"]>=85:
                winner=advanced[0]
                if winner.get("kind")=="embedded":
                    asset=embedded[winner["url"]]
                    colors=logo_colors(asset["bytes"],asset["media_type"])
                    if colors:
                        out["logo_candidates"].insert(0,{**winner,"image_verified":True})
                        out["logo_palette"]=colors
                elif not out["logo_candidates"] or winner["score"]>=out["logo_candidates"][0]["score"]:
                    out["logo_candidates"].insert(0,winner)
        except (ImportError,ValueError,KeyError,TypeError):pass
        # Keep a few additional public site images as unlabelled hard-negative candidates.
        known={c["url"] for c in out["logo_candidates"]};negatives=[]
        for d,head in page.images[:12]:
            desc=" ".join(str(d.get(k,"")) for k in ("alt","title","class","id")).lower()
            if re.search(r"avatar|portrait|gravatar|profile|social|facebook|instagram",desc):continue
            url=clean_url(base,d.get("data-src") or d.get("data-image") or d.get("src"))
            if not url or url in known or re.search(r"avatar|gravatar|tracking|pixel",url,re.I):continue
            known.add(url);negatives.append({"url":url,"score":10 if head else 0,"evidence":"Additional website image; label manually"})
            if len(negatives)==3:break
        out["training_candidates"]=negatives
        out["favicon_candidates"]=[clean_url(base,u) for u in page.icons[:3] if clean_url(base,u)]
        scores=collections.Counter();declared=collections.Counter()
        def score(text,weight):
            for col in raw_colors(text):
                if useful(col):scores[col]+=weight
            # Explicit primary/brand/accent custom variables carry stronger evidence.
            for match in re.finditer(r"--[\w-]*(?:primary|brand|accent)[\w-]*\s*:\s*([^;}]+)",text,re.I):
                for c in raw_colors(match[1]):
                    if useful(c):
                        scores[c]+=weight*8
                        declared[c]+=weight*8
        for theme in page.theme:score(theme,15)
        for inline in page.styles:score(inline,2)
        out["color_sources"].append(base)
        # Read only a few same-host stylesheets. Never follow a block or fetch huge bundles.
        host=urllib.parse.urlsplit(base).hostname
        for ref in dict.fromkeys(page.style_urls):
            if len(out["color_sources"])>=4:break
            url=clean_url(base,ref)
            if not url or urllib.parse.urlsplit(url).hostname!=host:continue
            if re.search(r"fonts|icon|bootstrap|jquery|normalize",url,re.I):continue
            try:
                if not robots_allowed(url):continue
                css,final,ctype=fetch(url,"text/css,*/*;q=0.1");score(css.decode("utf-8","replace"),1);out["color_sources"].append(final)
            except Exception:continue
        out["page_palette"]=palette(scores)
        out["declared_colors"]=[x["hex"] for x in palette(declared,2)]
        # Logos are inspected only in memory; URLs/colors retained, no logo copied to GitHub.
        if out["logo_candidates"] and not out["logo_palette"]:
            top=out["logo_candidates"][0]
            try:
                if robots_allowed(top["url"]):
                    img,url,ct=fetch(top["url"],"image/*")
                    if ct.startswith("image/"):out["logo_palette"]=logo_colors(img,ct);top["image_verified"]=True
            except Exception as e:top["image_error"]=type(e).__name__
        out["status"]="candidate_found" if out["logo_candidates"] or out["page_palette"] else "manual_review"
    except urllib.error.HTTPError as e:out.update(status="blocked_or_unavailable",error=f"Homepage HTTP {e.code}")
    except Exception as e:out.update(status="blocked_or_unavailable",error=str(e)[:150])
    return out
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("profiles",type=Path);parser.add_argument("--out",type=Path,required=True);args=parser.parse_args()
    profiles=json.loads(args.profiles.read_text())
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(audit,profiles))
    args.out.write_text(json.dumps(rows,indent=2)+"\n")
    for row in rows:
        print(row["brand"],row["status"],"logo",row["logo_candidates"][:1],"logo palette",row["logo_palette"],"CSS",row["page_palette"],row.get("error",""),flush=True)
if __name__=="__main__":main()
