#!/usr/bin/env python3
"""One manually approved free branding audit of deferred prospects; no mail, verification credits, or publication."""
import argparse,json,sys
from pathlib import Path
from collections import Counter
import refill
sys.path.insert(0,str(refill.ROOT/"tools"/"personalization"))
import auto_brand
import batch_pipeline

def run(store,max_sites=3):
    results=[]
    for row in [x for x in store.state["rows"] if x["status"]=="hold_brand_unavailable" and x.get("verification")=="valid"][:max(0,min(max_sites,10))]:
        # Do not repeat a known explicit website/robots denial.
        if row.get("brand_retry_at") or any(s in row.get("review_note","").lower() for s in ("robots disallows automated","robots http 401","robots http 403","robots http 429","homepage http 403","homepage http 429")):
            continue
        profile=row.get("profile") or row.get("previous_profile")
        if not profile or not profile.get("website"):continue
        row["brand_retry_at"]=refill.stamp()
        store.save()
        palette,status,notes=auto_brand.resolve(profile)
        row["brand_status"]=status;row["review_note"]=notes
        outcome={"id":row["id"],"status":status,"reason":notes}
        if palette and status in ("auto_brand_applied","reviewed_existing"):
            profile=dict(profile,brand_palette=palette)
            # New website concept uses approved brand palette; remains private and requires review.
            row["profile"]=profile
            row["status"]="verified"
            result=batch_pipeline.stage([profile],{},store.dir/"staged_previews",store.dir/f"branding-{row['id']}.csv")[0]
            if result["status"].startswith("STAGED"):
                row.update(status="staged",preview_url=result["preview_url"],staged_at=refill.stamp(),brand_basis=palette["evidence"])
                outcome["status"]="staged"
            else:
                row.update(status="hold_brand_review",review_note=result["notes"])
                outcome["status"]="hold_brand_review"
        elif status=="needs_brand_review":row["status"]="hold_brand_review"
        results.append(outcome)
        store.save()
    (store.dir/"branding-audit.json").write_text(json.dumps(results,indent=2)+"\n")
    print(json.dumps({"brand_audit":dict(Counter(x["status"] for x in results))}))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--state",required=True);p.add_argument("--max-sites",type=int,default=3)
    a=p.parse_args()
    with refill.Store(a.state) as s:run(s,a.max_sites)
