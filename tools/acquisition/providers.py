"""Read-only prospect discovery and email validation; never sends a message."""
import base64
import ipaddress
import json
import os
import re
import socket
from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit, urlencode, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser

MAPS_URL = "https://api.dataforseo.com/v3/serp/google/maps/live/advanced"
BULKO = "https://bulko.io/api/v1"
AGENT = "HardHatzSiteReview/1.0"
EMAIL = re.compile(r"[a-zA-Z0-9.!#$%&'*+/=?^_\x60{|}~-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
ROLE = ("info","contact","office","service","sales","hello","admin","support","team","bookings","dispatch")
BLOCKED_HOSTS = {"facebook.com","instagram.com","linkedin.com","yelp.com","google.com","bbb.org","googleusercontent.com","nextdoor.com"}
def host(url):
    try: return (urlsplit(url).hostname or "").lower().removeprefix("www.")
    except ValueError: return ""
def website(url):
    try:
        p=urlsplit(url)
        return p.scheme in ("http","https") and p.hostname and not p.username and not p.password and p.port in (None,80,443) and not any(host(url)==b or host(url).endswith("."+b) for b in BLOCKED_HOSTS)
    except (ValueError,TypeError): return False
def phone(value):
    d=re.sub(r"\D","",value or "")
    return d[-10:] if len(d) in (10,11) else ""
def norm(s): return " ".join(re.findall(r"[a-z0-9]+",str(s).casefold()))
def public_host(url):
    if not website(url): raise ValueError("Unsupported or third-party website")
    p=urlsplit(url)
    for addr in socket.getaddrinfo(p.hostname,p.port or (443 if p.scheme=="https" else 80),type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(addr[4][0]).is_global: raise ValueError("Nonpublic address")
class SameHost(HTTPRedirectHandler):
    def __init__(self,domain): self.domain=domain
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if host(newurl)!=self.domain: raise ValueError("Cross-domain redirect; review manually")
        public_host(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def fetch(url,limit=600000):
    public_host(url)
    req=Request(url,headers={"User-Agent":AGENT,"Accept":"text/html,text/plain;q=0.9"})
    with build_opener(SameHost(host(url))).open(req,timeout=10) as res:
        data=res.read(limit+1)
        if len(data)>limit: raise ValueError("Page exceeds safe size")
        return data.decode("utf-8","replace"),res.geturl()
class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.skip=0; self.text=[];self.mail=[];self.links=[];self.title=[];self.in_title=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("script","style","noscript","template","svg"): self.skip+=1
        if tag=="title":self.in_title=True
        if self.skip:return
        if tag=="a":
            u=a.get("href","")
            if u.startswith("mailto:"):
                e=unquote(u[7:].split("?")[0]).strip()
                if EMAIL.fullmatch(e):self.mail.append(e)
            elif u:self.links.append(u)
    def handle_endtag(self,tag):
        if tag in ("script","style","noscript","template","svg"):self.skip=max(0,self.skip-1)
        if tag=="title":self.in_title=False
    def handle_data(self,data):
        if self.skip:return
        self.text.append(data)
        if self.in_title:self.title.append(data)
def extract_contacts(url,data):
    page=Page();page.feed(data)
    text=" ".join(page.text);title=" ".join(page.title)
    if re.search(r"access denied|verify you are human|captcha|just a moment|domain for sale|parked domain",title,re.I):
        raise ValueError("Access challenge or parked site")
    emails=set(e.casefold().strip(".,;") for e in page.mail+EMAIL.findall(text))
    emails={e for e in emails if EMAIL.fullmatch(e) and not e.endswith((".png",".jpg",".webp",".svg")) and not e.startswith(("noreply@","no-reply@","example@")) and not e.endswith("@example.com")}
    emails=sorted(emails,key=lambda e:(e.split("@")[0] not in ROLE,e.split("@")[1]!=host(url),e))
    return {"title":title,"emails":emails,"links":page.links,"text":text[:150000]}
def inspect_site(url,max_pages=3):
    """The website and addresses are candidates until source/identity review."""
    p=urlsplit(url); robots_url=f"{p.scheme}://{p.netloc}/robots.txt"
    rp=RobotFileParser()
    try: raw,_=fetch(robots_url,120000);rp.parse(raw.splitlines())
    except HTTPError as e:
        if e.code==404:rp.parse([])
        else:raise ValueError(f"Robots unavailable: HTTP {e.code}")
    if not rp.can_fetch(AGENT,url):raise ValueError("Robots disallows homepage")
    raw,final=fetch(url);a=extract_contacts(final,raw)
    result={"website":final,"title":a["title"],"emails":[{"email":e,"source":final} for e in a["emails"]],"evidence":[{"url":final,"text":a["text"][:10000]}]}
    link_paths=[]
    for link in a["links"]:
        full=urljoin(final,link).split("#")[0].split("?")[0]
        if host(full)==host(final) and re.search(r"\b(contact|about|services)\b",urlsplit(full).path,re.I) and full not in (url,final) and full not in link_paths:
            link_paths.append(full)
    for link in link_paths[:max(0,min(max_pages,3)-1)]:
        if not rp.can_fetch(AGENT,link):continue
        try:
            raw,final2=fetch(link);b=extract_contacts(final2,raw)
        except (ValueError,HTTPError,OSError):
            # No attempts to bypass blocks or retry denied pages.
            continue
        result["emails"].extend({"email":e,"source":final2} for e in b["emails"])
        result["evidence"].append({"url":final2,"text":b["text"][:10000]})
    seen=set();result["emails"]=[x for x in result["emails"] if not (x["email"] in seen or seen.add(x["email"]))]
    return result

def json_request(method,url,authorization,payload=None):
    body=json.dumps(payload).encode() if payload is not None else None
    req=Request(url,data=body,method=method,headers={"Authorization":authorization,"Content-Type":"application/json","Accept":"application/json"})
    # API calls are not retried automatically: a timed-out POST may already be billable.
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*a,**kw): raise ValueError("Unexpected API redirect")
    with build_opener(NoRedirect()).open(req,timeout=60) as res:return json.load(res)
def maps_query(keyword,location):
    login=os.environ.get("DATAFORSEO_LOGIN","");password=os.environ.get("DATAFORSEO_PASSWORD","")
    if not login or not password:raise ValueError("Missing DataForSEO API credentials")
    auth="Basic "+base64.b64encode((login+":"+password).encode()).decode()
    return json_request("POST",MAPS_URL,auth,[{"keyword":keyword,"location_name":location,"language_code":"en","depth":100,"search_places":False}])
def parse_maps(response,niche,market):
    if response.get("status_code")!=20000:raise ValueError("DataForSEO request failed")
    rows=[]
    for task in response.get("tasks",[]):
        if task.get("status_code")!=20000:raise ValueError("DataForSEO task failed")
        for result in task.get("result") or []:
            for item in result.get("items") or []:
                if item.get("type")!="maps_search" or item.get("is_directory_item") or not item.get("title") or not item.get("place_id"):continue
                loc=item.get("address_info") or {}
                if loc.get("country_code")!="US":continue
                city=loc.get("city") or "";state=loc.get("region") or ""
                rows.append({"company":item["title"],"niche":niche,"city":city,"state":state,
                             "phone":item.get("phone") or "","website":item.get("url") or "",
                             "place_id":item["place_id"],"source":"https://www.google.com/maps/search/?"+urlencode({"api":1,"query":item["title"]+" "+city+" "+state,"query_place_id":item["place_id"]}),
                             "market":market,"category":item.get("category") or "","status":"candidate"})
    return rows
def bulko_verify(email):
    key=os.environ.get("BULKO_API_KEY","")
    if not key:raise ValueError("Missing Bulko API key")
    auth="Bearer "+key
    s=json_request("GET",BULKO+"/suppressions/check?"+urlencode({"email":email,"stream":"marketing"}),auth)
    if s.get("success") is not True:raise ValueError("Suppression check failed")
    # Fail closed when service response cannot confirm the address is not suppressed.
    value=s.get("suppressed",s.get("is_suppressed",None))
    if value is True:return "suppressed"
    if value is not False:raise ValueError("Unrecognized suppression response; review API schema")
    v=json_request("POST",BULKO+"/verify",auth,{"email":email})
    if v.get("success") is not True:raise ValueError("Verification failed")
    result=v.get("result")
    status=result.get("status") if isinstance(result,dict) else None
    if status not in {"valid","invalid","accept_all","unknown","disposable","role"}:raise ValueError("Unrecognized verification response")
    return status
