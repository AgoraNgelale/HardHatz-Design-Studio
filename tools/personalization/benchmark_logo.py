"""Benchmark company-disjoint logo ranking against the earlier markup heuristic."""
import argparse, json, collections
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import precision_score,recall_score
import logo_lab as lab
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("reviewed_json",type=Path)
p.add_argument("--model-out",type=Path,required=True)
args=p.parse_args()
data=[r for r in json.loads(args.reviewed_json.read_text()) if r.get("label") in (0,1) and r.get("features") and all(k in r["features"] for k in lab.FEATURES)]
g=np.array([r['prospect_id'] for r in data]);y=np.array([r['label'] for r in data]);X=np.array([[r['features'][k] for k in lab.FEATURES] for r in data]);ids=set(g)
if len(ids)<20:raise SystemExit(f"Only {len(ids)} labeled company groups, not sufficient to train")
for tr,va in GroupShuffleSplit(n_splits=30,test_size=.25,random_state=19).split(X,y,g):
 if len(set(y[tr]))==2 and len(set(y[va]))==2 and len({g[i] for i in va if y[i]==1})>=4:break
else:raise SystemExit("No balanced holdout")
def metrics(scores,threshold):
 per={}
 for i,score in zip(va,scores):
  if g[i] not in per or score>per[g[i]][0]:per[g[i]]=(float(score),int(y[i]))
 eligible={g[i] for i in va if y[i]==1};correct=sum(gid in eligible and v[1]==1 for gid,v in per.items())
 pred={gid:v for gid,v in per.items() if v[0]>=threshold};right=sum(v[1]==1 for v in pred.values())
 return {'holdout_sites_with_extracted_logo':len(eligible),'holdout_sites':len(per),'unfiltered_top1_correct':correct,'unfiltered_top1_recall':correct/max(1,len(eligible)),'unfiltered_top1_precision':correct/max(1,len(per)),'threshold':threshold,'confident_predictions':len(pred),'confident_correct':right,'confident_precision':right/max(1,len(pred)),'confident_recall':right/max(1,len(eligible)),'abstained':len(per)-len(pred)}
baseline=np.array([data[i]['features']['dom_score'] for i in va])
metrics_baseline=metrics(baseline,.65)
scale=StandardScaler().fit(X[tr]);model=LogisticRegression(class_weight='balanced',max_iter=1000,random_state=19,C=1.).fit(scale.transform(X[tr]),y[tr])
scores=model.predict_proba(scale.transform(X[va]))[:,1]
ranker_metrics=metrics(scores,.75)
# Additional diagnostic: baseline feature stack vs new pixel features, evaluated once on same split.
base_cols=[lab.FEATURES.index(k) for k in lab.BASE_FEATURES]
s0=StandardScaler().fit(X[tr][:,base_cols]);m0=LogisticRegression(class_weight='balanced',max_iter=1000,random_state=19).fit(s0.transform(X[tr][:,base_cols]),y[tr]);s0scores=m0.predict_proba(s0.transform(X[va][:,base_cols]))[:,1]
report={"status":"experimental; human review required","labeled_companies":len(ids),"unique_labeled_candidates":len(data),"positive_candidates":int(y.sum()),"negative_candidates":int((y==0).sum()),"companies_with_usable_logo":len({g[i] for i in range(len(g)) if y[i]==1}),"train_companies":len(set(g[tr])),"holdout_companies":len(set(g[va])),"training_candidates":len(tr),"holdout_candidates":len(va),"dom_heuristic_baseline":metrics_baseline,"ranker_without_pixel_features":metrics(s0scores,.75),"ranker_with_pixels":ranker_metrics,"candidate_precision_at_075":float(precision_score(y[va],scores>=.75,zero_division=0)),"candidate_recall_at_075":float(recall_score(y[va],scores>=.75,zero_division=0)),"vision_model_used":bool(np.any(X[:,lab.FEATURES.index("vision_logo")])),"threshold_calibration":"0.75 fixed before holdout; sample size limits confidence."}
model_out={"features":lab.FEATURES,"mean":scale.mean_.tolist(),"scale":scale.scale_.tolist(),"coef":model.coef_[0].tolist(),"intercept":model.intercept_[0],"metrics":report}
args.model_out.write_text(json.dumps(model_out,indent=2)+"\n")
print(json.dumps(report,indent=2))
