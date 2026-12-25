#!/usr/bin/env python3
"""HardHatz private replenishment queue. Discovers/stages; never launches email."""
import argparse,csv,datetime as dt,fcntl,hashlib,json,os,re,sys,tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
import providers as api

ROOT=Path(__file__).resolve().parents[2]
DEFAULT_TARGET=300
LOCKED={"scheduled","contacted","replied","onboarding","client","exited","opted_out","hold_conflict"}
WORK={"candidate","source_review","reviewed","verified","staged"}
NICHES={"backflow","septic"}
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat()
def day():return dt.datetime.now(dt.timezone.utc).date().isoformat()
def niche(s):
    s=str(s).casefold()
    return "backflow" if "backflow" in s else "septic" if "septic" in s else ""
def norm_brand(s):
    return " ".join(w for w in api.norm(s).split() if w not in {"llc","inc","corp","co","ltd","company"})
def keys(r):
    vals=set()
    name=norm_brand(r.get("company",""));city=api.norm(r.get("city",""));state=api.norm(r.get("state",""))
    if name and city and state:vals.add(("local",name+"|"+city+"|"+state))
    if r.get("place_id"):vals.add(("place",str(r["place_id"])))
    if r.get("legacy_id"):vals.add(("legacy",str(r["legacy_id"])))
    if api.phone(r.get("phone")):vals.add(("phone",api.phone(r["phone"])))
    if r.get("email") and api.EMAIL.fullmatch(r["email"]):vals.add(("email",r["email"].casefold()))
    if api.website(r.get("website","")): vals.add(("host",api.host(r["website"])))
    return vals
def private_dir(path):
    p=Path(path).expanduser().resolve()
    if p==ROOT or ROOT in p.parents:raise ValueError("State must be outside the public repository")
    p.mkdir(parents=True,exist_ok=True,mode=0o700)
    return p
def blank():return {"version":1,"next_id":100000,"rows":[],"queries":{},"usage":{}}
class Store:
    def __init__(self,dir):self.dir=private_dir(dir);self.path=self.dir/"queue.json";self.lock=None
    def __enter__(self):
        self.lock=(self.dir/"queue.lock").open("a")
        fcntl.flock(self.lock,fcntl.LOCK_EX)
        self.state=json.loads(self.path.read_text()) if self.path.exists() else blank()
        if self.state.get("version")!=1:raise ValueError("Unsupported queue version")
        return self
    def save(self):
        fd,name=tempfile.mkstemp(dir=self.dir,prefix=".queue-")
        with os.fdopen(fd,"w") as f:json.dump(self.state,f,indent=2);f.write("\n")
        os.replace(name,self.path)
    def __exit__(self,*_):fcntl.flock(self.lock,fcntl.LOCK_UN);self.lock.close()
def by_id(state,id):
    return next((x for x in state["rows"] if x["id"]==id or x.get("legacy_id")==id),None)
def add(state,item):
    item={k:v for k,v in item.items() if v is not None}
    if not item.get("company"):return "invalid"
    newkeys=keys(item)
    hits=[r for r in state["rows"] if keys(r)&newkeys]
    if len(hits)>1:
        # Multiple matching identities require manual resolution; do not create a contactable duplicate.
        for r in hits:
            if r.get("status") not in LOCKED:r["status"]="hold_conflict"
        return "conflict"
    if hits:
        r=hits[0]
        for k,v in item.items():
            if v and not r.get(k) and k not in ("status","id"):r[k]=v
        if item.get("status") in LOCKED and r["status"] not in LOCKED:r["status"]=item["status"]
        return "duplicate"
    item.setdefault("status","candidate")
    if item.get("legacy_id") and re.fullmatch(r"HH-\d{4,6}",item["legacy_id"]) and not by_id(state,item["legacy_id"]):
        item["id"]=item["legacy_id"]
    else:
        while by_id(state,"HH-"+str(state["next_id"])):state["next_id"]+=1
        item["id"]="HH-"+str(state["next_id"]);state["next_id"]+=1
    item["created"]=stamp();state["rows"].append(item);return "added"
def stats(state,target=DEFAULT_TARGET):
    counts=Counter(r["status"] for r in state["rows"])
    ready=counts["ready"];gap=max(0,target-ready)
    return {"target":target,"ready":ready,"gap":gap,"tracked":len(state["rows"]),"by_status":dict(sorted(counts.items())),
            "in_process":sum(r["status"] in WORK and r.get("niche") in NICHES for r in state["rows"]),"queued_queries":len(state["queries"])}
def csvrows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def initial_registry_status(n,site,email):
    """A preliminary niche/ownership label or site quality is not a rejection.
    Business identity, service relevance and a published contact still require review.
    Other trades remain visible for template expansion.
    """
    if n not in NICHES:return "expansion_review"
    return "candidate" if site and not email else "source_review"

def seed(state,folder):
    """Import active pilot first; do not treat prior raw records as permission to email."""
    folder=Path(folder)
    active=folder/"outreach-pilot"/"HardHatz_56_Outreach_Revised_Drafts.csv"
    verified=folder/"outreach-pilot"/"HardHatz_First_100_Verified_Results.csv"
    raw=folder/"hardhatz-national-prospect-queue.csv"
    maps=folder/"maps-pilot"/"HardHatz_Maps_Discovery_Pilot.csv"
    if not all(p.is_file() for p in (active,verified,raw,maps)):raise ValueError("Existing pilot data incomplete")
    summary=Counter()
    for x in csvrows(active):
        summary[add(state,{"legacy_id":x["prospect_id"],"company":x["company"],"email":x["to"],"verification":"valid",
                           "preview_url":x["demo_url"],"status":"scheduled","campaign":"existing-approved-wave-1"})]+=1
    for x in csvrows(verified):
        v=x.get("mailbox_status","")
        summary[add(state,{"legacy_id":x["prospect_id"],"company":x["company"],"niche":niche(x["niche"]),"city":x["city"],"state":x["state"],
                           "phone":x["public_business_phone"],"email":x["public_business_email"],"email_source":x["email_source"],
                           "website":x["website"],"source":x["source_url"],"status":"source_review" if v=="valid" else "hold_verification",
                           "prior_verification":v,"prior_verification_date":"2026-12-24"})]+=1
    for x in csvrows(raw):
        n=niche(x["niche"])
        status=initial_registry_status(n,x["published_website"],x["published_business_contact_email"])
        summary[add(state,{"legacy_id":x["prospect_id"],"company":x["company"],"niche":n,"city":x["city"],"state":x["state"],
                           "phone":x["public_business_phone"],"email":x["published_business_contact_email"],"website":x["published_website"],
                           "source":x["source_url"],"source_record":x["source_record"],"source_type":x["registry_status"],
                           "status":status,"priority":x["priority"],"preliminary_fit":x["business_fit"]})]+=1
    for x in csvrows(maps):
        n=niche(x["niche"])
        summary[add(state,{"legacy_id":"MAP-"+x["place_id"],"place_id":x["place_id"],"company":x["company"],"niche":n,"city":x["city"],"state":x["state"],
                           "phone":x["business_phone"],"website":x["official_website"] or x["maps_website"],"email":x["public_business_email"],
                           "email_source":x["email_source"],"source":x["source"],"status":"candidate" if n and x["maps_website"] and not x["status"].startswith("Hold") else "source_review"})]+=1
    return dict(summary)
def plan(state,config):
    s=stats(state,config.get("target",DEFAULT_TARGET))
    s["next_queries"]=[]
    if s["gap"] and s["in_process"]<s["gap"]*2:
        for market in config["markets"]:
            for n,k in (("backflow","backflow testing"),("septic","septic tank pumping")):
                key=n+"|"+market
                if key not in state["queries"]:s["next_queries"].append({"key":key,"niche":n,"keyword":k,"market":market})
    return s
def budget(state,kind,cap,requested):
    return max(0,min(requested,cap-int(state["usage"].get(day(),{}).get(kind,0))))
def charge_attempt(store,kind):
    usage=store.state["usage"].setdefault(day(),{})
    usage[kind]=usage.get(kind,0)+1
    store.save()
def reviewed_profile(row,review):
    p=review.get("profile")
    if not isinstance(p,dict) or p.get("prospect_id")!=row["id"] or norm_brand(p.get("brand",""))!=norm_brand(row["company"]) or p.get("template")!=row.get("niche"):
        raise ValueError("Reviewed profile identity mismatch")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{5,63}",p.get("preview_id","")):raise ValueError("Invalid preview ID")
    return p
def qualification(review):
    """Accept a practical prospecting screen, not proof of legal ownership or license renewal."""
    if review.get("screening_standard")=="practical_volume_first":
        if review.get("apparent_independent") is not True or review.get("relevant_business") is not True or review.get("public_business_contact_reviewed") is not True:
            raise ValueError("Practical qualification requires apparent local independence, service fit and published business contact")
        sources={k:review.get(k,"") for k in ("ownership_source","certification_source")}
        for u in sources.values():
            parsed=urlsplit(u)
            if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError("Practical qualification requires source evidence")
        return {**sources,"screening_standard":"practical_volume_first","independent_business_reviewed":True,"apparent_independent":True,
                "certification_reviewed":review.get("certification_reviewed") is True,"certification_basis":review.get("certification_basis","public_business_source"),"checked_at":stamp()}
    # Retain legacy strict screen for historically reviewed entries.
    if review.get("independent_business_reviewed") is not True or review.get("certification_reviewed") is not True:
        raise ValueError("Independent business ownership and current certification must be reviewed")
    sources={k:review.get(k,"") for k in ("ownership_source","certification_source")}
    for u in sources.values():
        parsed=urlsplit(u)
        if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Qualification requires source URLs")
    return {**sources,"independent_business_reviewed":True,"certification_reviewed":True,"checked_at":stamp()}

def review(store,items):
    for x in items:
        r=by_id(store.state,x.get("id",""))
        if not r:raise ValueError("Unknown prospect")
        if r["status"] in LOCKED:raise ValueError("Cannot review an active or retired prospect as new")
        if x.get("approved") is not True:
            r["status"]="hold_review";continue
        if x.get("identity_reviewed") is not True or x.get("relevant_business") is not True or x.get("public_business_contact_reviewed") is not True:
            raise ValueError("Identity, relevance and published business contact must be reviewed")
        email=str(x.get("email","")).casefold()
        src=x.get("email_source","")
        if not api.EMAIL.fullmatch(email) or urlsplit(src).scheme!="https" or not urlsplit(src).hostname:
            raise ValueError("Invalid reviewed contact/source")
        if any(other is not r and other.get("email","").casefold()==email for other in store.state["rows"]):
            raise ValueError("Email already belongs to another tracked record")
        p=reviewed_profile(r,x)
        # Preserve prior practical qualification when the same contact and company
        # receive a reviewed demo profile. Never requalify unchanged evidence.
        existing=r.get("qualification") or {}
        qualified=existing if existing.get("screening_standard")=="practical_volume_first" and r.get("email","").casefold()==email else qualification(x)
        if any(other is not r and other.get("profile",{}).get("preview_id")==p["preview_id"] for other in store.state["rows"]):
            raise ValueError("Preview ID already in use")
        previous_email=str(r.get("verification_email") or r.get("email") or "").casefold()
        previous_result=r.get("verification") or r.get("prior_verification")
        previous_date=r.get("verified_at") or r.get("prior_verification_date")
        r.update(email=email,email_source=src,profile=p,status="reviewed",reviewed_at=stamp(),qualification=qualified)
        # A fresh qualification must not consume another credit for an unchanged,
        # previously checked inbox. Suppressions must still be checked before sending.
        if previous_email==email and previous_result in {"valid","unknown","invalid","accept_all","catch_all","suppressed"} and previous_date:
            r.update(verification=previous_result,verification_email=email,verified_at=previous_date,
                     status="verified" if previous_result=="valid" else "opted_out" if previous_result=="suppressed" else "hold_verification")
        else:
            r.pop("verification",None)
            r.pop("verification_email",None)
            r.pop("verified_at",None)
            r.pop("prior_verification",None)
            r.pop("prior_verification_date",None)
    store.save()
def cycle(store,config,live=False,max_searches=0,max_verifications=0,max_sites=0):
    s=plan(store.state,config)
    if not live or not s["gap"]:return {"dry_run":not live,"summary":s}
    state=store.state;result=Counter()
    # Prefer existing businesses, never retry prior denials automatically.
    for r in [x for x in state["rows"] if x.get("status")=="candidate"][:max(0,min(max_sites,config["max_sites_per_run"]))]:
        if not api.website(r.get("website","")):
            r["status"]="source_review";r["review_note"]="Need independently confirmed business source";continue
        r["status"]="source_review";store.save()
        try:r["site_evidence"]=api.inspect_site(r["website"]);result["website_researched"]+=1
        except Exception as e:r["review_note"]="Website unavailable or restricted ("+type(e).__name__+"); manual review";result["website_held"]+=1
        store.save()
    for r in [x for x in state["rows"] if x["status"]=="reviewed"][:budget(state,"verifications",config["daily_verification_cap"],max_verifications)]:
        charge_attempt(store,"verifications")
        # Persist attempt before external call; no automatic reattempt after ambiguous failure.
        r["status"]="verification_pending_review";store.save()
        try:
            v=api.bulko_verify(r["email"]);r["verification"]=v;r["verification_email"]=r["email"];r["verified_at"]=stamp()
            r["status"]="verified" if v=="valid" else "opted_out" if v=="suppressed" else "hold_verification"
            result["verification_"+v]+=1
        except Exception:r["review_note"]="Verification response uncertain; inspect before retry";result["verification_held"]+=1;store.save();break
        store.save()
    for q in plan(state,config)["next_queries"][:budget(state,"maps",config["daily_maps_cap"],max_searches)]:
        charge_attempt(store,"maps");state["queries"][q["key"]]={"attempted_at":stamp(),"status":"pending_review"};store.save()
        try:
            resp=api.maps_query(q["keyword"],q["market"])
            records=api.parse_maps(resp,q["niche"],q["market"])
            for row in records:result["map_"+add(state,row)]+=1
            state["queries"][q["key"]].update(status="complete",cost_usd=resp.get("cost"),matches=len(records))
            result["map_queries"]+=1
        except Exception:
            state["queries"][q["key"]]["note"]="Request uncertain or failed; no automatic retry";result["map_query_held"]+=1;store.save();break
        store.save()
    result["staged"]+=stage(store,limit=min(s["gap"],100))["staged"]
    return {"dry_run":False,"results":dict(result),"summary":stats(state,config["target"])}
def stage(store,limit=100):
    """Existing generator consumes reviewed profiles, not raw candidates."""
    sys.path.insert(0,str(ROOT/"tools"/"personalization"))
    import batch_pipeline
    rows=[r for r in store.state["rows"] if r["status"]=="verified" and r.get("verification")=="valid" and r.get("profile")][:limit]
    if not rows:return {"staged":0}
    out=store.dir/"staged_previews";report=store.dir/"staging-report.csv"
    profiles=[]
    for r in rows:
        p=dict(r["profile"])
        if r.get("website") and p.get("reference_kind")=="registry":
            p["_brand_website_candidate"]=r["website"]
        profiles.append(p)
    results=batch_pipeline.stage(profiles,{},out,report)
    for x in results:
        r=by_id(store.state,x["prospect_id"])
        if x["status"].startswith("STAGED"):r.update(status="staged",preview_url=x["preview_url"],staged_at=stamp(),brand_status=x.get("brand_status"),brand_basis=x.get("brand_basis"))
        else:
            status={"unavailable_brand_review":"hold_brand_unavailable","needs_brand_review":"hold_brand_review"}.get(x.get("brand_status"),"hold_review")
            r.update(status=status,review_note=x.get("notes","Generator held profile"),brand_status=x.get("brand_status"))
    store.save()
    return {"staged":sum(x["status"].startswith("STAGED") for x in results),"report":str(report)}
def mark_ready(store,items,mailing_address):
    """A human/agent validates publication and copy; sending still requires separate approval."""
    if not mailing_address.strip():raise ValueError("A valid business mailing address is required")
    for x in items:
        r=by_id(store.state,x.get("id",""))
        if not r or r["status"]!="staged" or r.get("verification")!="valid":raise ValueError("Prospect is not staged and verified")
        # Legacy staged demos need the same qualification review before outreach.
        if not r.get("qualification"):
            r["qualification"]=qualification(x)
        if x.get("visual_reviewed") is not True or x.get("published_verified") is not True or x.get("copy_reviewed") is not True:
            raise ValueError("Visual, publication and draft review required")
        if x.get("preview_url")!=r["preview_url"]:raise ValueError("Preview link mismatch")
        opening=str(x.get("personalized_opening","")).strip()
        if not opening or len(opening)>350:raise ValueError("One verified, personalized opening required")
        company=r["company"]
        salutation=str(x.get("salutation") or company+" team")
        body=(f"Hey {salutation},\n\n{opening} I went ahead and put together a clean, modern website that I think better represents your business.\n\n"
              f"You can take a look at it here: {r['preview_url']}\n\nIf you like it, you can have it. No worries otherwise.\n\n"
              f"Agora\nHardHatz Web Design\nWebsite design offer\n{mailing_address}\nNot interested? Reply STOP and we won't email you again.")
        r.update(status="ready",draft={"subject":"New website for "+company,"body":body,"to":r["email"]},ready_at=stamp())
    store.save()
def suggested_profile(r):
    """Only literal, source-backed service observations; a draft requires review."""
    evidence=r.get("site_evidence",{});pages=evidence.get("evidence",[])
    url=evidence.get("website","");city=r.get("city","");state=r.get("state","")
    if not url.startswith("https://") or not city or not state or not pages or r.get("niche") not in NICHES:return None
    # Company identity still requires review; avoid claiming service areas, longevity, or certification.
    text=" ".join(x.get("text","") for x in pages)
    words=norm_brand(r["company"]).split()
    if not words or not all(w in api.norm(text+" "+evidence.get("title","")).split() for w in words):return None
    if r["niche"]=="backflow":
        rules=[("Backflow testing",r"backflow.{0,45}(?:test|inspect)|(?:test|inspect).{0,45}backflow"),
               ("Backflow repair",r"backflow.{0,45}repair|repair.{0,45}backflow"),
               ("Backflow installation",r"backflow.{0,45}(?:install|replace)|(?:install|replace).{0,45}backflow")]
        description="Ask about backflow service and test requirements."
        descriptor="Backflow services"
    else:
        rules=[("Septic pumping",r"septic.{0,40}pump|pump.{0,40}septic"),
               ("Septic repair",r"septic.{0,40}repair|repair.{0,40}septic"),
               ("Septic inspections",r"septic.{0,40}inspect|inspect.{0,40}septic")]
        description="Ask about septic service for your property."
        descriptor="Septic services"
    services=[]
    for i,(service,pattern) in enumerate(rules,1):
        for page in pages:
            if re.search(pattern,page["text"],re.I) and page["url"].startswith("https://"):
                services.append({"name":service,"description":"Ask about "+service.lower()+".","source":page["url"],"photo_slot":i});break
    if not services:return None
    area=city+", "+state
    slug=re.sub(r"[^a-z0-9]+","-",norm_brand(r["company"])).strip("-")[:44]
    slug=(slug or "business")+"-"+hashlib.sha256(r["id"].encode()).hexdigest()[:8]
    return {"prospect_id":r["id"],"preview_id":slug,"template":r["niche"],"brand":r["company"],
            "descriptor":descriptor,"area":area,"area_short":area,"website":url,"reference_kind":"registry",
            "headline":"Service help.","accent_headline":"Made simple.","description":description,
            "about":r["company"]+" offers "+", ".join(x["name"].lower() for x in services)+".",
            "about_source":url,"area_source":r.get("source") or url,"checked_on":day(),"services":services}
def export_review(store,limit=100):
    rows=[]
    for r in store.state["rows"]:
        if r["status"]!="source_review":continue
        if r.get("niche") not in NICHES:continue
        rows.append({"id":r["id"],"company":r["company"],"city":r.get("city"),"state":r.get("state"),"niche":r.get("niche"),
                     "source":r.get("source"),"website":r.get("website"),"existing_email_candidate":r.get("email"),
                     "site_evidence":r.get("site_evidence"),"profile_suggestion":suggested_profile(r),"approved":False,
                     "identity_reviewed":False,"relevant_business":False,"public_business_contact_reviewed":False})
    # Existing website evidence and published email candidates are efficient to review.
    # A failed fetch is not a disqualification or proof that the website is broken.
    def review_order(x):
        row=by_id(store.state,x["id"])
        return (not bool(x.get("site_evidence")),
                not str(row.get("review_note","")).startswith("Website unavailable"),
                not bool(x.get("existing_email_candidate")))
    rows.sort(key=review_order)
    out=store.dir/"review-packet.json";out.write_text(json.dumps(rows[:limit],indent=2))
    return {"review_candidates":len(rows[:limit]),"file":str(out)}
def lifecycle(store,items):
    for x in items:
        r=by_id(store.state,x.get("id",""))
        status=x.get("status")
        if not r or x.get("reviewed") is not True or status not in {"scheduled","contacted","replied","onboarding","client","exited","opted_out"}:
            raise ValueError("A reviewed pipeline state and existing prospect are required")
        if r["status"] in {"exited","opted_out","client"} and status not in {"exited","opted_out","client"}:
            raise ValueError("Retired, opted-out and client records cannot re-enter acquisition")
        if r["status"] not in {"ready","scheduled","contacted","replied","onboarding","client","exited","opted_out"} and status not in {"exited","opted_out"}:
            raise ValueError("Unready prospect cannot be scheduled or contacted")
        r["status"]=status;r["status_checked_at"]=stamp()
    store.save()
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--state",type=Path,required=True)
    a.add_argument("--config",type=Path,default=Path(__file__).with_name("config.json"))
    sub=a.add_subparsers(dest="cmd",required=True)
    sub.add_parser("plan");p=sub.add_parser("seed");p.add_argument("folder",type=Path)
    p=sub.add_parser("cycle");p.add_argument("--live",action="store_true");p.add_argument("--max-searches",type=int,default=0);p.add_argument("--max-verifications",type=int,default=0);p.add_argument("--max-sites",type=int,default=0)
    p=sub.add_parser("review");p.add_argument("reviews",type=Path)
    p=sub.add_parser("stage");p.add_argument("--limit",type=int,default=100)
    p=sub.add_parser("mark-ready");p.add_argument("reviews",type=Path);p.add_argument("--mailing-address-file",type=Path,required=True)
    p=sub.add_parser("export-review");p.add_argument("--limit",type=int,default=100)
    p=sub.add_parser("lifecycle");p.add_argument("updates",type=Path)
    sub.add_parser("export-drafts")
    args=a.parse_args();config=json.loads(args.config.read_text())
    with Store(args.state) as st:
        if args.cmd=="seed":result={"seed":seed(st.state,args.folder),"summary":stats(st.state,config["target"])};st.save()
        elif args.cmd=="plan":result=plan(st.state,config)
        elif args.cmd=="cycle":
            if min(args.max_searches,args.max_verifications,args.max_sites)<0:raise ValueError("Limits must be nonnegative")
            result=cycle(st,config,args.live,args.max_searches,args.max_verifications,args.max_sites)
        elif args.cmd=="review":review(st,json.loads(args.reviews.read_text()));result=stats(st.state,config["target"])
        elif args.cmd=="stage":result=stage(st,args.limit)
        elif args.cmd=="mark-ready":mark_ready(st,json.loads(args.reviews.read_text()),args.mailing_address_file.read_text().strip());result=stats(st.state,config["target"])
        elif args.cmd=="export-review":result=export_review(st,args.limit)
        elif args.cmd=="lifecycle":lifecycle(st,json.loads(args.updates.read_text()));result=stats(st.state,config["target"])
        else:
            out=st.dir/"ready-drafts.csv";rows=[{"prospect_id":r["id"],"company":r["company"],"preview_url":r["preview_url"],**r["draft"]} for r in st.state["rows"] if r["status"]=="ready"]
            with out.open("w",newline="",encoding="utf-8") as f:
                w=csv.DictWriter(f,fieldnames=["prospect_id","company","preview_url","subject","body","to"]);w.writeheader();w.writerows(rows)
            result={"drafts":len(rows),"file":str(out),"sent":0}
        print(json.dumps(result,indent=2))
if __name__=="__main__":main()
