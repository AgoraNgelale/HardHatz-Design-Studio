"""Resolve a company palette before staging; no copied logo is published."""
from urllib.parse import urlsplit
import brand_audit as ba

def host(url):
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")

def resolve(profile):
    """Return (palette, status, reason). Existing review is authoritative."""
    if profile.get("brand_palette"):
        return profile["brand_palette"], "reviewed_existing", "Previously reviewed company palette"
    if profile.get("_brand_fallback_reason"):
        return None,"fallback_brand_unavailable",str(profile["_brand_fallback_reason"])[:200]
    site=profile.get("_brand_website_candidate") or (profile.get("website") if profile.get("reference_kind","website")=="website" else None)
    if not site:
        return None,"no_confirmed_website","No identified company website; template palette used"
    if not site.startswith("https://"):
        return None,"fallback_brand_unavailable","Company site lacks a confirmed HTTPS URL; use approved palette"
    result=ba.audit({**profile,"website":site})
    if result.get("status")=="blocked_or_unavailable":
        return None,"fallback_brand_unavailable","Brand access: "+str(result.get("error") or "unavailable or restricted")[:150]
    if host(result.get("website",site))!=host(site):
        return None,"fallback_brand_unclear","Website redirected to a different domain; keep template palette rather than borrowing another brand"
    if profile.get("reference_kind")=="registry" and not result.get("identity_match"):
        return None,"fallback_brand_unclear","Candidate company website identity not confirmed"
    primary=secondary=evidence=None
    top=(result.get("logo_candidates") or [{}])[0]
    logo=[x.get("hex") for x in result.get("logo_palette",[]) if x.get("hex") and ba.useful(x["hex"])]
    # Use only a strong identified logo with inspected image colors; never use a first-image guess.
    def hue_distance(x,y):
        h1=ba.hsv(x)[0];h2=ba.hsv(y)[0];d=abs(h1-h2)
        return min(d,1-d)
    page=[x.get("hex") for x in result.get("page_palette",[]) if x.get("hex") and ba.useful(x["hex"])]
    strong_single=(len(result.get("logo_candidates") or [])==1 and top.get("score",0)>=70 and logo and page and hue_distance(logo[0],page[0])<.09)
    if (top.get("score",0)>=85 or strong_single) and top.get("image_verified") and logo:
        primary=logo[0];secondary=logo[1] if len(logo)>1 else None;evidence="company logo colors (automatic)"
    else:
        theme=result.get("site_theme") or {}
        theme_colors=[]
        for k in ("action","fill-accent-1","fill-accent-2","fill-accent-3"):
            c=theme.get(k)
            if c and ba.useful(c) and c not in theme_colors:theme_colors.append(c)
        if theme_colors:
            # Match the dominant page family first, then use the action
            # color as the accent, when the explicit Wix palette substantiates it.
            primary=min(theme_colors,key=lambda c:hue_distance(c,page[0])) if page else theme_colors[0]
            secondary=next((c for c in theme_colors if c!=primary),None)
            evidence="explicit website theme (automatic)"
        else:
            declared=result.get("declared_colors") or []
            if declared:
                primary=declared[0];secondary=declared[1] if len(declared)>1 else None;evidence="explicit website brand colors (automatic)"
    if not primary:
        return None,"fallback_brand_unclear","Site accessible but no reliable brand palette; use approved template palette"
    colors={"primary":primary,"source_url":result["website"],"evidence":evidence,"reviewed":True,"selection_method":"automatic_evidence"}
    if secondary:colors["secondary"]=secondary
    return colors,"auto_brand_applied",evidence
