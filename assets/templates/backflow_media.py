"""Pick distinct, service-relevant illustrative images for backflow pages."""
import hashlib
import html
import re

# 1–3 are the original service images. 4 belongs to the process section.
ALTS = {
    1: "Close-up of a backflow assembly and test kit",
    2: "Technician using a wrench on a backflow assembly",
    3: "Installed outdoor backflow assembly",
    5: "Residential backflow test beside a home",
    6: "Commercial backflow inspection in a utility room",
    7: "Technician maintaining landscape irrigation valves",
    8: "Worker installing landscape drainage",
    9: "Technician testing an outdoor backflow assembly",
    10: "Backflow repair parts and hand tools on a workbench",
    11: "Technician working on a new outdoor backflow installation",
    12: "Technician inspecting multiple backflow assemblies",
}
CARDS = re.compile(r'<article class="service-card[^"]*">.*?</article>', re.S)
PHOTO = re.compile(r'class="service-photo photo-(\d+)"([^>]*?)aria-label="[^"]*"')
CSS_VERSION = "aa-master-26-service-photos-2"

def choices(name, fallback=1):
    name = html.unescape(name).casefold()
    if "drainage" in name or "water feature" in name: return (8,)
    if "irrigation" in name or "sprinkler" in name: return (7, 6)
    if "multiple" in name or "multi-device" in name: return (12, 6)
    if "commercial" in name or "industrial" in name: return (6, 12)
    if "residential" in name or re.search(r'\bhome\b', name): return (5, 9)
    if "new assembly" in name: return (11, 3)
    if "test" in name or "inspect" in name or "certif" in name: return (1, 9, 5)
    if "repair" in name or "maintenance" in name: return (2, 10)
    if "install" in name or "replacement" in name: return (3, 11)
    return {1:(1, 9, 5), 2:(2, 10), 3:(3, 11)}.get(fallback,(fallback,))

def select(name, brand, used, fallback=1, master=False):
    options = choices(name, fallback)
    if master:
        # A diverse original master: a technician testing, bench repair, and field installation.
        preferred = {1:9,2:10,3:11}.get(options[0], options[0])
        return preferred
    # Stable across rebuilds; the same service gets the same image on every page.
    if len(options) > 1 and options[0] in (1,2,3):
        digest = hashlib.sha256((brand.casefold()+"|"+str(options[0])).encode()).digest()
        n = digest[0] % len(options)
        options = options[n:] + options[:n]
    return next((s for s in options if s not in used),options[0])

def label(slot):
    return "Illustrative photo: "+ALTS[slot]+"; not actual company work"

def refresh_style(markup):
    return re.sub(r'((?:brand-)?styles\.css\?v=)aa-master-26(?:-service-photos-2)?(?=")',r'\g<1>'+CSS_VERSION,markup)

def apply_home(markup, brand, master=False):
    used=set()
    def update(m):
        card=m.group(0)
        name=re.search(r'<h3>(.*?)</h3>',card,re.S)
        old=PHOTO.search(card)
        if not name or not old: raise ValueError("Unrecognized backflow card")
        slot=select(name[1],brand,used,int(old[1]),master)
        used.add(slot)
        return PHOTO.sub(lambda p: f'class="service-photo photo-{slot}"{p[2]}aria-label="{html.escape(label(slot),quote=True)}"', card,count=1)
    return refresh_style(CARDS.sub(update,markup))
