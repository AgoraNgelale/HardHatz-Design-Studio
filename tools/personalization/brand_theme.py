"""Brand-tone remapping of the approved master stylesheet without altering layout or animation."""
import colorsys, re
from pathlib import Path

COLOR=re.compile(r'#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![\w-])')
def expand(value):
    x=value.lstrip("#").lower()
    if len(x) in (3,4):x="".join(c*2 for c in x)
    return x
def rgb(x):return tuple(int(x[i:i+2],16)/255 for i in (0,2,4))
def lum(rgb):
    return sum(w*(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4) for c,w in zip(rgb,(.2126,.7152,.0722)))
def family(token):
    h,l,s=colorsys.rgb_to_hls(*rgb(expand(token)))
    if s<.07 or l>.965 or l<.025:return None
    if .19<=h<=.525:return "primary"
    if .035<=h<=.178 and s>.22 and l<.94:return "secondary"
    return None
def token_name(x):return "--hh-c-"+expand(x)
def make_stylesheet(css):
    return COLOR.sub(lambda m:f"var({token_name(m[1])},#{m[1]})" if family(m[1]) else m[0],css)
def valid_color(c):return isinstance(c,str) and bool(re.fullmatch(r"#[0-9a-fA-F]{6}",c))
def remap(token,target):
    original=expand(token);h,l,s=colorsys.rgb_to_hls(*rgb(original));th,tl,ts=colorsys.rgb_to_hls(*rgb(expand(target)))
    # Match each original color's relative luminance instead of blindly replacing
    # all green/metal shades with one hex. Maintains the original contrast hierarchy.
    sat=min(.94,max(.07,s*(.85+.3*ts))) if ts>=.10 else min(.09,ts*.6)
    desired=lum(rgb(original));lo,hi=0.,1.
    for _ in range(24):
        mid=(lo+hi)/2
        if lum(colorsys.hls_to_rgb(th,mid,sat))<desired:lo=mid
        else:hi=mid
    result=colorsys.hls_to_rgb(th,(lo+hi)/2,sat)
    return "#"+''.join(f"{round(c*255):02x}" for c in result)+original[6:]
def theme_vars(css,primary,secondary=None):
    if not valid_color(primary) or (secondary and not valid_color(secondary)):raise ValueError("Invalid brand color")
    mapped={}
    for m in COLOR.finditer(css):
        fam=family(m[1]);target=primary if fam=="primary" else secondary if fam=="secondary" else None
        if target:mapped[token_name(m[1])]=remap(m[1],target)
    return ":root{"+''.join(f"{k}:{v};" for k,v in sorted(mapped.items()))+"}"
def prepare_styles(root):
    for kind in ("backflow","septic"):
        folder=root/kind
        css=(folder/"styles.css").read_text()
        (folder/"brand-styles.css").write_text(make_stylesheet(css))
if __name__=="__main__":
    prepare_styles(Path(__file__).resolve().parents[2]/"assets/templates")

