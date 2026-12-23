#!/usr/bin/env python3
"""Private logo asset extraction, OCR, optional vision scoring, and trainable ranking."""
import argparse, collections, colorsys, concurrent.futures, csv, hashlib, io, json, math, re, shutil, subprocess, tempfile
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
import brand_audit
from PIL import Image

BASE_FEATURES=["dom_score","explicit_logo","brand_name_match","header_evidence","ocr_match","horizontal","transparent","log_area","saturated_palette","vision_logo"]
VISUAL_FEATURES=["pixel_flatness","color_entropy","dominant_color_share","edge_density","contrast_span","near_white_share","near_black_share","text_length","image_alpha_share"]
FEATURES=BASE_FEATURES+VISUAL_FEATURES
NEG=re.compile(r"gravatar|avatar|facebook|instagram|google[-_ ]?review|rating[-_ ]?star|visa|mastercard|paypal|bbb[-_ ]|social[-_ ]",re.I)
def words(s):return set(re.findall(r"[a-z0-9]{2,}",str(s).lower()))
def distinctive(name):
    return words(name)-{"and","the","llc","inc","co","service","services","septic","backflow","testing","pumping","environmental","solutions"}
def overlap(a,b):
    a=distinctive(a);b=words(b)
    return len(a&b)/max(len(a),1)

def ocr(img):
    if not shutil.which("tesseract"):return ""
    img=img.convert("RGBA")
    alpha=img.getchannel("A");small=img.copy();small.thumbnail((128,128))
    sample=[(r+g+b)/3 for r,g,b,a in small.getdata() if a>180]
    bg="#1f2833" if sample and sum(sample)/len(sample)>205 and alpha.getextrema()[0]<128 else "white"
    canvas=Image.new("RGBA",img.size,bg);canvas.alpha_composite(img);img=canvas.convert("RGB")
    if img.width<500:
        scale=min(4,500/max(img.width,1));img=img.resize((round(img.width*scale),round(img.height*scale)))
    img.thumbnail((1300,1300))
    raw=io.BytesIO();img.save(raw,format="PNG")
    try:
        response=subprocess.run(["tesseract","stdin","stdout","--psm","11"],input=raw.getvalue(),capture_output=True,timeout=10,check=False)
        return re.sub(r"\s+"," ",response.stdout.decode("utf-8","replace")).strip()[:250]
    except (subprocess.TimeoutExpired,OSError):return ""

def pixel_palette(img):
    x=img.convert("RGBA");x.thumbnail((256,256));cnt=collections.Counter()
    for r,g,b,a in x.getdata():
        if a<128:continue
        # Bin similar pixels; preserve dark, white and gray as well as saturated colors.
        key=tuple(min(255,round(c/10)*10) for c in (r,g,b));cnt[key]+=1
    total=sum(cnt.values()) or 1
    return [{"hex":"#"+''.join(f"{v:02X}" for v in rgb),"pixel_share":round(n/total,3)} for rgb,n in cnt.most_common(7)]

def visual_features(img):
    """Small image statistics that distinguish flat glyph/wordmark assets from photos."""
    import numpy as np
    rgba=img.convert("RGBA");rgba.thumbnail((128,128));a=np.asarray(rgba,dtype=float)/255
    mask=a[:,:,3]>.5
    transparent=1-float(mask.mean())
    if not mask.any():return {k:0. for k in VISUAL_FEATURES if k!="text_length"}
    # White composite, but retain original transparency as a separate feature.
    pix=a[:,:,:3]*a[:,:,3:]+1-a[:,:,3:]
    ink=pix[mask]
    q=(ink*15).astype(int);_,freq=np.unique(q,axis=0,return_counts=True);f=freq/freq.sum()
    gray=pix[:,:,0]*.299+pix[:,:,1]*.587+pix[:,:,2]*.114
    diffs=np.concatenate((np.abs(np.diff(gray,axis=0)).ravel(),np.abs(np.diff(gray,axis=1)).ravel()))
    return {"pixel_flatness":float((diffs<.02).mean()) if len(diffs) else 1.,
       "color_entropy":float(-(f*np.log2(f)).sum()/12),
       "dominant_color_share":float(f.max()),"edge_density":float((diffs>.12).mean()) if len(diffs) else 0.,
       "contrast_span":float(gray.max()-gray.min()),
       "near_white_share":float((ink.min(axis=1)>.91).mean()),"near_black_share":float((ink.max(axis=1)<.14).mean()),
       "image_alpha_share":transparent}

class LocalVision:
    """Optional frozen local CLIP checkpoint: no API calls or weight downloads."""
    def __init__(self,model_dir):
        import torch
        from transformers import CLIPModel,CLIPProcessor
        self.torch=torch
        self.model=CLIPModel.from_pretrained(model_dir,local_files_only=True).eval()
        self.processor=CLIPProcessor.from_pretrained(model_dir,local_files_only=True)
    def predict(self,img,labels):
        inputs=self.processor(text=labels,images=img.convert("RGB"),return_tensors="pt",padding=True)
        with self.torch.no_grad():
            scores=self.model(**inputs).logits_per_image.softmax(dim=-1)[0].tolist()
        return [{"label":l,"relative_score":round(float(s),4)} for l,s in sorted(zip(labels,scores),key=lambda v:-v[1])]
    def describe(self,img):
        return {
           "asset_type":self.predict(img,["an image of a company logo with the business name","a photograph of a vehicle or worker","an unrelated icon or badge","a website banner or marketing advertisement"]),
           "font_style_candidates":self.predict(img,["logo with sans serif lettering","logo with serif lettering","logo with script or handwritten lettering","logo with slab serif lettering","logo with no text or abstract custom lettering"]),
           "motif_candidates":self.predict(img,["water droplet or wave icon","pipe, plumbing valve, or gauge icon","truck or equipment icon","shield or badge icon","stylized letter or monogram","nature or environmental imagery","text-only business wordmark","abstract geometric company emblem"]),
           "note":"Prompt-relative similarity, not measured certainty or an exact font identification."
        }

def extract(row,c,private_dir,vision=None):
    r={"prospect_id":row["prospect_id"],"brand":row["brand"],"page_url":row["website"],"asset_url":c["url"],"dom_score":c.get("score",0),"evidence":c.get("evidence",""),"label":None}
    if c.get("image_error") or row.get("status")=="blocked_or_unavailable":
        r["status"]="held_previous_access_issue";return r
    if NEG.search(c["url"]):
        r["status"]="excluded_unrelated_asset";return r
    try:
        if not brand_audit.robots_allowed(c["url"]):
            r["status"]="asset_not_accessible";return r
        data,final,ctype=brand_audit.fetch(c["url"],"image/*")
        digest=hashlib.sha256(data).hexdigest();r.update(asset_url=final,sha256=digest,media_type=ctype,size_bytes=len(data))
        if ctype=="image/svg+xml":
            # Preserve bytes privately; do not execute or render arbitrary SVG documents.
            root=ET.fromstring(data);texts=[n.text.strip() for n in root.iter() if n.tag.split("}")[-1]=="text" and n.text and n.text.strip()]
            r.update(format="SVG",ocr_text=" ".join(texts),palette=brand_audit.logo_colors(data,ctype),font_style_candidates=[],motif_candidates=[],vector_viewbox=root.attrib.get("viewBox"),font_family_declared=sorted({n.attrib["font-family"] for n in root.iter() if "font-family" in n.attrib}))
            from logo_discovery import render_svg
            raster=render_svg(data)
            if raster is not None:
                r.update(width=raster.width,height=raster.height,ocr_text=ocr(raster) or r["ocr_text"],visual_features=visual_features(raster),palette=pixel_palette(raster))
                if vision:r["vision"]=vision.describe(raster)
            ext=".svg"
        else:
            if not ctype.startswith("image/"):raise ValueError("Not an image")
            img=Image.open(io.BytesIO(data));img.load()
            w,h=img.size;alpha=img.convert("RGBA").getchannel("A").histogram()
            r.update(format=img.format,width=w,height=h,transparent_share=round(sum(alpha[:128])/max(w*h,1),3),ocr_text=ocr(img),palette=pixel_palette(img),dominant_brand_ink=brand_audit.logo_colors(data,ctype))
            ext={"PNG":".png","JPEG":".jpg","WEBP":".webp","GIF":".gif","AVIF":".avif","TIFF":".tiff","ICO":".ico"}.get(img.format)
            if not ext:raise ValueError("Unsupported image format")
            r["visual_features"]=visual_features(img)
            if vision:r["vision"]=vision.describe(img)
        local=private_dir/f"{row['prospect_id']}-{digest[:16]}{ext}"
        local.write_bytes(data)
        r.update(status="review_required",asset_filename=local.name,permission="NOT AUTHORIZED FOR PUBLIC REUSE")
        r["features"]=features(r)
    except Exception as e:r.update(status="asset_unavailable",error=repr(e)[:180])
    return r

def features(r):
    w,h=max(1,r.get("width",1)),max(1,r.get("height",1))
    evidence=(r.get("evidence","")+" "+r.get("asset_url","")).lower()
    ink=r.get("dominant_brand_ink",r.get("palette",[]))
    vision=r.get("vision",{}).get("asset_type",[])
    score=next((x["relative_score"] for x in vision if x["label"].startswith("an image of a company logo")),0.)
    base=dict(zip(BASE_FEATURES,[
        min(1,r.get("dom_score",0)/100),float("logo" in evidence or "wordmark" in evidence),
        overlap(r["brand"],evidence),float("header" in evidence or "first image" in evidence),
        overlap(r["brand"],r.get("ocr_text","")),float(1.2<=w/h<=6),float(r.get("transparent_share",0)>.02),
        min(1,math.log1p(w*h)/16),min(1,len(ink)/5),score
    ]))
    base.update({k:float(r.get("visual_features",{}).get(k,0)) for k in VISUAL_FEATURES})
    base["text_length"]=min(1,len(r.get("ocr_text",""))/60)
    return base
def collect(audit,out,vision_dir=None,include_negatives=False):
    rows=json.loads(audit.read_text());out.mkdir(parents=True,exist_ok=True)
    vision=LocalVision(vision_dir) if vision_dir else None
    tasks=[(row,c) for row in rows for c in (row.get("logo_candidates",[])[:5]+(row.get("training_candidates",[])[:3] if include_negatives else []))]
    # Vision inference stays sequential on CPU. No patient or private visitor info is captured.
    if vision:results=[extract(row,c,out,vision) for row,c in tasks]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(lambda x:extract(x[0],x[1],out),tasks))
    (out/"candidates.json").write_text(json.dumps(results,indent=2)+"\n")
    with (out/"review.csv").open("w",newline="",encoding="utf-8") as f:
        fields=["prospect_id","brand","asset_filename","asset_url","status","ocr_text","label","font_style","motif","notes"]
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in results:w.writerow({k:r.get(k,"") for k in fields})
    print(f"{len(results)} candidates, {sum(r['status']=='review_required' for r in results)} original image assets extracted privately")
    return results

def apply_labels(candidates,review_csv,output):
    data=json.loads(candidates.read_text());index={(r["prospect_id"],r["asset_url"]):r for r in data}
    with review_csv.open(newline="",encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            key=(row["prospect_id"],row["asset_url"]);label=str(row.get("label","")).strip()
            if label in ("0","1") and key in index and index[key].get("features"):
                index[key]["label"]=int(label);index[key]["font_style_reviewed"]=row.get("font_style","");index[key]["motif_reviewed"]=row.get("motif","");index[key]["review_notes"]=row.get("notes","")
    output.write_text(json.dumps(data,indent=2)+"\n");return sum(r.get("label") in (0,1) for r in data)

def train(data,output,min_companies=20):
    """Train logistic ranking on reviewed labels; validate on entirely held-out companies."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import GroupShuffleSplit
    from sklearn.metrics import precision_score,recall_score
    import numpy as np
    rows=[r for r in data if r.get("label") in (0,1) and r.get("features")]
    groups=np.array([r["prospect_id"] for r in rows]);labels=np.array([r["label"] for r in rows])
    if len(set(groups))<min_companies or (labels==1).sum()<min_companies//2 or (labels==0).sum()<min_companies//2:
        raise ValueError(f"Not enough independent labeled companies: {len(set(groups))}; collect at least {min_companies}.")
    X=np.array([[r["features"][k] for k in FEATURES] for r in rows])
    # Select a deterministic group split with both classes in train and validation.
    for tr,va in GroupShuffleSplit(n_splits=20,test_size=.25,random_state=19).split(X,labels,groups):
        if len(set(labels[tr]))==2 and len(set(labels[va]))==2:break
    else:raise ValueError("Independent split needs both classes")
    scale=StandardScaler().fit(X[tr]);model=LogisticRegression(class_weight="balanced",max_iter=1000,random_state=19).fit(scale.transform(X[tr]),labels[tr])
    scores=model.predict_proba(scale.transform(X[va]))[:,1];pred=scores>=.75
    # Top-ranked correct logo, with abstention when score < .75.
    per_company={}
    for index,score in zip(va,scores):
        id=groups[index]
        if id not in per_company or score>per_company[id][0]:per_company[id]=(float(score),int(labels[index]))
    eligible={g for g in groups[va] if any(labels[i]==1 for i in va if groups[i]==g)}
    top_correct=sum(g in eligible and per_company[g][1]==1 and per_company[g][0]>=.75 for g in per_company)
    top_predictions=sum(v[0]>=.75 for v in per_company.values())
    report={"training_companies":len(set(groups[tr])),"holdout_companies":len(set(groups[va])),"heldout_candidates":len(va),"threshold":.75,"candidate_precision":float(precision_score(labels[va],pred,zero_division=0)),"candidate_recall":float(recall_score(labels[va],pred,zero_division=0)),"company_top1_correct":top_correct,"company_logo_present":len(eligible),"company_predictions":top_predictions,"company_top1_recall":top_correct/max(1,len(eligible)),"company_top1_precision":top_correct/max(1,top_predictions)}
    export={"features":FEATURES,"mean":scale.mean_.tolist(),"scale":scale.scale_.tolist(),"coef":model.coef_[0].tolist(),"intercept":model.intercept_[0],"metrics":report}
    output.write_text(json.dumps(export,indent=2)+"\n")
    return report

def rank(model,rows):
    m=json.loads(model.read_text());results=[]
    for r in rows:
        if not r.get("features"):continue
        if any(k not in r["features"] for k in m["features"]):
            results.append({**r,"ranking_score":0.0,"prediction":"hold — re-extract with latest visual features"});continue
        z=m["intercept"]+sum(w*(r["features"][k]-mu)/s for k,w,mu,s in zip(m["features"],m["coef"],m["mean"],m["scale"]))
        probability=1/(1+math.exp(-max(-60,min(60,z))))
        results.append({**r,"ranking_score":round(probability,4),"prediction":"review" if probability>=.75 else "hold"})
    return sorted(results,key=lambda x:(x["prospect_id"],-x["ranking_score"]))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    c=sub.add_parser("collect");c.add_argument("audit",type=Path);c.add_argument("--private-dir",type=Path,required=True);c.add_argument("--vision-model-dir",type=Path);c.add_argument("--include-negatives",action="store_true")
    l=sub.add_parser("label");l.add_argument("candidates",type=Path);l.add_argument("review_csv",type=Path);l.add_argument("--out",type=Path,required=True)
    t=sub.add_parser("train");t.add_argument("labels",type=Path);t.add_argument("--out",type=Path,required=True)
    r=sub.add_parser("rank");r.add_argument("model",type=Path);r.add_argument("candidates",type=Path);r.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.cmd=="collect":collect(a.audit,a.private_dir,a.vision_model_dir,a.include_negatives)
    elif a.cmd=="label":print("Reviewed labels:",apply_labels(a.candidates,a.review_csv,a.out))
    elif a.cmd=="train":print(json.dumps(train(json.loads(a.labels.read_text()),a.out),indent=2))
    else:a.out.write_text(json.dumps(rank(a.model,json.loads(a.candidates.read_text())),indent=2)+"\n")
