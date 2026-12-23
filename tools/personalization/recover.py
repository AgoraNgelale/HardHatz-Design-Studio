#!/usr/bin/env python3
"""Run enhanced discovery on pages previously reachable but without a verified logo.
Do not retry prior blocked sites or asset origins. Original assets remain private.
"""
import argparse, concurrent.futures, hashlib, io, json, re, threading, urllib.parse, urllib.error, urllib.robotparser
from pathlib import Path
import brand_audit as ba, logo_lab as lab, logo_discovery as ld
from PIL import Image
def origin(url):
 p=urllib.parse.urlsplit(url);return p.scheme+'://'+p.netloc
class RobotPolicy:
 def __init__(self,holds=()):self.cache={};self.lock=threading.Lock();self.holds=set(holds)
 def permitted(self,url):
  key=origin(url)
  if key in self.holds:return False,"held_previous_asset_policy"
  with self.lock:result=self.cache.get(key)
  if result is None:
   try:
    data,_,_=ba.fetch(key+"/robots.txt","text/plain")
    p=urllib.robotparser.RobotFileParser();p.parse(data.decode("utf-8","replace").splitlines());result=(p,"robots_policy")
   except urllib.error.HTTPError as e:result=(e.code in (404,410),f"robots_http_{e.code}")
   except Exception as e:result=(False,"robots_unavailable_"+type(e).__name__)
   with self.lock:self.cache[key]=result
  rp,reason=result
  allowed=rp if isinstance(rp,bool) else rp.can_fetch("HardHatzBrandAudit",url)
  return allowed,reason if allowed else (reason if isinstance(rp,bool) else "robots_disallow")
def save_embedded(row,c,data,out):
 raw=data["bytes"];ctype=data["media_type"];sha=hashlib.sha256(raw).hexdigest()
 ext={"image/svg+xml":".svg","image/png":".png","image/jpeg":".jpg","image/webp":".webp","image/gif":".gif"}[ctype]
 path=out/f"{row['prospect_id']}-{sha[:16]}{ext}"
 r={"prospect_id":row["prospect_id"],"brand":row["brand"],"page_url":row["website"],"asset_url":row["website"]+"#inline-"+sha[:12],"status":"review_required","source_type":"embedded","sha256":sha,"asset_filename":path.name,"media_type":ctype,"dom_score":c["score"],"evidence":c["evidence"],"permission":"NOT AUTHORIZED FOR PUBLIC REUSE","label":None}
 if ctype=="image/svg+xml":
  if not ld.safe_svg_bytes(raw):return None
  r["format"]="SVG";r["palette"]=ba.logo_colors(raw,ctype)
  raster=ld.render_svg(raw)
  if raster is not None:r.update(width=raster.width,height=raster.height,ocr_text=lab.ocr(raster),visual_features=lab.visual_features(raster),palette=lab.pixel_palette(raster))
 else:
  try:
   img=Image.open(io.BytesIO(raw));img.load()
   if min(img.size)<12:return None
   r.update(format=img.format,width=img.width,height=img.height,ocr_text=lab.ocr(img),palette=lab.pixel_palette(img),dominant_brand_ink=ba.logo_colors(raw,ctype),visual_features=lab.visual_features(img))
  except Exception:return None
 path.write_bytes(raw);r["features"]=lab.features(r);return r
def run_one(site,prior_assets,prior_origins,out,policy):
 result={"prospect_id":site["prospect_id"],"brand":site["brand"],"website":site["website"],"candidates":[],"textmarks":[],"retrieved_assets":[]}
 try:
  allow,why=policy.permitted(site["website"])
  if not allow:result.update(status="homepage_held",reason=why);return result
  raw,base,ct=ba.fetch(site["website"],"text/html,application/xhtml+xml")
  if ct not in ("text/html","application/xhtml+xml"):result.update(status="not_html");return result
  result["website"]=base;cands,embedded,textmarks=ld.detect(raw,base,site["brand"])
  result.update(status="discovered",candidates=cands,textmarks=textmarks)
  # Keep the actual candidate URL as metadata when access is unavailable. Don't work around blocks.
  remote=0
  for c in cands:
   if c["kind"]=="embedded":
    r=save_embedded({**site,"website":base},c,embedded[c["url"]],out)
    if r:result["retrieved_assets"].append(r)
    continue
   url=c["url"]
   if url in prior_assets:
    c["retrieval_status"]="previously_attempted";continue
   if origin(url) in prior_origins:
    c["retrieval_status"]="held_previous_asset_policy";continue
   if remote>=2 or c["score"]<55:continue
   allow,why=policy.permitted(url)
   if not allow:c["retrieval_status"]=why;continue
   remote+=1
   r=lab.extract({**site,"website":base},c,out)
   c["retrieval_status"]=r.get("status")
   if r.get("asset_filename"):result["retrieved_assets"].append(r)
  return result
 except urllib.error.HTTPError as e:result.update(status="homepage_unavailable",reason=f"HTTP {e.code}")
 except Exception as e:result.update(status="unavailable",reason=repr(e)[:120])
 return result
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("prior_jsonl",type=Path);p.add_argument("labels",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
 previous=[json.loads(s) for s in a.prior_jsonl.open()];labels=json.loads(a.labels.read_text())
 cases=[r for r in previous if r["site"]["status"]=="candidate_found" and not any(labels.get(c.get("asset_filename"),{}).get("label")==1 for c in r["candidates"])]
 a.out.mkdir(parents=True,exist_ok=True);assets=a.out/"assets";assets.mkdir(exist_ok=True)
 held_origins={origin(c["asset_url"]) for r in previous for c in r["candidates"] if c.get("status")=="asset_not_accessible"}
 policy=RobotPolicy(held_origins);ba.robots_allowed=lambda u:policy.permitted(u)[0]
 print("Eligible reachable pages:",len(cases),"; previously unavailable asset origins held:",len(held_origins),flush=True)
 def job(r):return run_one(r["site"],{c["asset_url"] for c in r["candidates"]},held_origins,assets,policy)
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  results=[]
  for f in concurrent.futures.as_completed([pool.submit(job,r) for r in cases]):
   r=f.result();results.append(r);print(r["brand"],r["status"],len(r["candidates"]),"candidates",len(r["retrieved_assets"]),"new assets",len(r["textmarks"]),"textmarks",flush=True)
   (a.out/"recovery.json").write_text(json.dumps(results,indent=2)+"\n")
if __name__=="__main__":main()
