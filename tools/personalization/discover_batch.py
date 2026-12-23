#!/usr/bin/env python3
"""Enhanced logo discovery for new reviewed company profiles; original assets stay private."""
import argparse,concurrent.futures,json
from pathlib import Path
import brand_audit as ba
from recover import RobotPolicy,run_one
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("profiles",type=Path);p.add_argument("--out",type=Path,required=True);p.add_argument("--workers",type=int,default=4);a=p.parse_args()
 profiles=json.loads(a.profiles.read_text());a.out.mkdir(parents=True,exist_ok=True);assets=a.out/"assets";assets.mkdir(exist_ok=True)
 policy=RobotPolicy();ba.robots_allowed=lambda u:policy.permitted(u)[0]
 seen=set();rows=[]
 for x in profiles:
  site={"prospect_id":x["prospect_id"],"brand":x["brand"],"website":x["website"]}
  if site["prospect_id"] in seen:raise ValueError("Duplicate prospect ID")
  seen.add(site["prospect_id"]);rows.append(site)
 with concurrent.futures.ThreadPoolExecutor(max_workers=max(1,min(a.workers,4))) as pool:
  results=list(pool.map(lambda site:run_one(site,set(),set(),assets,policy),rows))
 result=[r for x in results for r in x["retrieved_assets"]]
 (a.out/"discovery.json").write_text(json.dumps(results,indent=2)+"\n")
 (a.out/"candidates.json").write_text(json.dumps(result,indent=2)+"\n")
 print(f"{len(rows)} sites, {len(result)} image candidates available for visual review, {sum(bool(r['textmarks']) for r in results)} text-wordmark candidates.")
if __name__=="__main__":main()
