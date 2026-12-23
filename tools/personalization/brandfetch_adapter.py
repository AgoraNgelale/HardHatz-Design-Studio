#!/usr/bin/env python3
"""Optional fallback: official Brand API metadata. No logo CDN scraping, no automatic publishing."""
import argparse,json,os,re,urllib.parse,urllib.request,urllib.error
from pathlib import Path
def requested_domain(site):
 host=urllib.parse.urlsplit(site).hostname or ""
 host=host.lower().removeprefix("www.")
 if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}",host):raise ValueError("Company site must have a public DNS hostname")
 return host
def parse_response(data,domain,company):
 returned=str(data.get("domain","")).lower().removeprefix("www.")
 domain_match=returned==domain or domain.endswith("."+returned) and bool(returned)
 # An API result is a candidate, not verification of reuse rights or exact brand identity.
 return {"company":company,"requested_domain":domain,"reported_domain":returned,"reported_name":data.get("name"),"domain_match":domain_match,
         "status":"review_required" if domain_match else "hold_domain_mismatch",
         "logo_candidate_urls":[{"type":x.get("type"),"theme":x.get("theme"),"formats":[{k:f.get(k) for k in ("format","src","width","height")} for f in x.get("formats",[]) if f.get("src")]} for x in data.get("logos",[]) if x.get("type") in ("logo","symbol")],
         "color_candidates":data.get("colors",[]),"font_candidates":data.get("fonts",[]),"provider_quality_score":data.get("qualityScore"),"source":"Brandfetch Brand API",
         "note":"Review domain/name, assets, colors, font licenses and authorization. Provider data is not automatically published or used for training."}
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):raise ValueError("Unexpected redirect; credentials not forwarded")

def request_one(domain,key):
 url="https://api.brandfetch.io/v2/brands/domain/"+urllib.parse.quote(domain,safe="")
 req=urllib.request.Request(url,headers={"Authorization":"Bearer "+key,"Accept":"application/json","User-Agent":"HardHatz brand enrichment"})
 # Only now calls the documented metadata endpoint. Do not download logo API URLs programmatically.
 with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as r:return json.loads(r.read(2_000_000))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("profiles",type=Path);p.add_argument("--out",type=Path,required=True);p.add_argument("--max-requests",type=int,default=10);p.add_argument("--authorized-free-trial",action="store_true",help="Confirm the account holder authorized spending trial credits.")
 a=p.parse_args()
 if not a.authorized_free_trial:raise SystemExit("Requires owner approval to use provider credits.")
 if not 1<=a.max_requests<=100:raise SystemExit("Cap the trial at 100 or fewer requests.")
 key=os.getenv("BRANDFETCH_API_KEY")
 if not key:raise SystemExit("Set your private BRANDFETCH_API_KEY in the environment.")
 profiles=json.loads(a.profiles.read_text());seen=set();out=[]
 for p in profiles:
  domain=requested_domain(p["website"])
  if domain in seen:continue
  if len(seen)>=a.max_requests:break
  seen.add(domain)
  try:r=parse_response(request_one(domain,key),domain,p["brand"])
  except urllib.error.HTTPError as e:
   r={"company":p["brand"],"requested_domain":domain,"status":"provider_error","http_status":e.code}
   out.append(r);a.out.write_text(json.dumps(out,indent=2)+"\n")
   # Stop if credentials, billing, policy access, or rate caps prevent further use.
   if e.code in (401,402,403,429):break
   continue
  except Exception as e:r={"company":p["brand"],"requested_domain":domain,"status":"unavailable","error_type":type(e).__name__}
  out.append(r);a.out.write_text(json.dumps(out,indent=2)+"\n")
 print("Provider lookups attempted:",len(seen),"; result records:",len(out))
if __name__=="__main__":main()
