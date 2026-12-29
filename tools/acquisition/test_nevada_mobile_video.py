"""Mobile-specific, isolated UI test for the Nevada Silver native video player."""
import functools
import http.server
import socketserver
import threading
import shutil
import time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
# Safari hardware decoders need sane H.264 profile and level signaling.
asset=ROOT/"assets/previews/nevada-silver-construction/hero-project-highlights-mobile.mp4"
data=asset.read_bytes(); avcc=data.index(b"avcC")+4
assert data[avcc]==1 and data[avcc+1]==66 and data[avcc+3]<=31, "Hero MP4 must use baseline H.264 level 3.1 or lower"
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=socketserver.TCPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_address[1]}/assets/previews/nevada-silver-construction/#featured-film"
def wait_until(page, expr, seconds=15):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if page.evaluate(expr): return
        page.wait_for_timeout(100)
    video=page.evaluate("()=>({ready:document.querySelector('#nv-project-video').readyState,paused:document.querySelector('#nv-project-video').paused,time:document.querySelector('#nv-project-video').currentTime,error:document.querySelector('#nv-project-video').error?.message})")
    raise AssertionError(f"Timed out: {expr}; {video}")
with sync_playwright() as p:
    executable=shutil.which("google-chrome") or shutil.which("google-chrome-stable") or shutil.which("chromium")
    assert executable,"Runner chrome executable missing"
    browser=p.chromium.launch(executable_path=executable,args=["--no-sandbox"])
    for width,height in [(390,844),(320,568),(844,390)]:
        ctx=browser.new_context(viewport={"width":width,"height":height},is_mobile=True,has_touch=True,device_scale_factor=1)
        ctx.route("**/*",lambda route: route.continue_() if route.request.url.startswith("http://127.0.0.1:") else route.abort())
        page=ctx.new_page()
        page.goto(url,wait_until="domcontentloaded")
        marks=page.evaluate("""()=>[...document.querySelectorAll('.site-loader .brand-symbol,.header .brand-symbol,.footer-grid .brand-symbol')].map(el=>({bg:getComputedStyle(el).backgroundColor,blend:getComputedStyle(el).mixBlendMode,shadow:getComputedStyle(el).boxShadow}))""")
        assert len(marks)>=3 and all(m["bg"]=="rgba(0, 0, 0, 0)" and m["blend"]=="screen" and m["shadow"]=="none" for m in marks),marks
        page.locator("button[data-nv-choice=en]").click()
        assert page.locator("#nv-hero-video").count()==1
        assert page.locator("#nv-hero-video source").get_attribute("src").endswith("hero-project-highlights-mobile.mp4")
        if width==390:
            page.locator("#nv-hero-video").evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
            wait_until(page,"()=>{const v=document.querySelector('#nv-hero-video');return v.readyState>=2 && v.currentTime>0 && !v.paused && v.duration>12 && v.duration<15 && v.muted && v.loop}")
            assert page.locator("#nv-hero-fallback").is_hidden()
            page.locator("#nv-hero-video-toggle").tap()
            wait_until(page,"()=>document.querySelector('#nv-hero-video').paused")
            page.locator("#nv-hero-video-toggle").tap()
            wait_until(page,"()=>!document.querySelector('#nv-hero-video').paused")
        page.locator(".nv-project-video-wrap").evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
        wait_until(page,"()=>document.body.classList.contains('nv-video-in-view')")
        print("before",width,page.evaluate("""()=>({inner:[innerWidth,innerHeight],client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,wide:[...document.querySelectorAll("body *")].filter(el=>{const r=el.getBoundingClientRect();return r.width>0 && r.right>document.documentElement.clientWidth+2}).slice(0,12).map(el=>({tag:el.tagName,cls:String(el.className).slice(0,80),right:Math.round(el.getBoundingClientRect().right)}))})"""))
        inline=page.evaluate("""()=>{const r=document.querySelector('.nv-video-screen').getBoundingClientRect(),v=document.querySelector('#nv-project-video');return {ratio:r.width/r.height,fit:getComputedStyle(v).objectFit}}""")
        assert abs(inline["ratio"]-18/17)<0.05 and inline["fit"]=="cover",inline
        page.screenshot(path=f"/tmp/nv-video-before-{width}.png")
        page.locator("#nv-video-fullscreen").tap()
        wait_until(page,"()=>document.querySelector('.nv-project-video-wrap').classList.contains('nv-video-expanded')")
        detail=page.evaluate("""()=>{const w=document.querySelector('.nv-project-video-wrap'),v=document.querySelector('#nv-project-video'),b=document.querySelector('#nv-video-fullscreen'),r=w.getBoundingClientRect(),br=b.getBoundingClientRect(),vr=v.getBoundingClientRect();return {viewport:[innerWidth,innerHeight],rect:[r.x,r.y,r.width,r.height],toolbar:[br.x,br.y,br.width,br.height],video:[vr.x,vr.y,vr.width,vr.height],overflow:document.documentElement.scrollWidth>innerWidth,cta:getComputedStyle(document.querySelector('.nv-mobile-cta')).visibility}}""")
        assert page.locator("#nv-project-video").evaluate("v=>getComputedStyle(v).objectFit")=="contain"
        print(width,height,detail)
        assert detail["toolbar"][1]+detail["toolbar"][3]<=height+1,detail
        assert detail["toolbar"][0]+detail["toolbar"][2]<=width+1,detail
        assert detail["video"][1]+detail["video"][3]<=height+1,detail
        assert not detail["overflow"],detail
        assert detail["cta"]=="hidden",detail
        page.screenshot(path=f"/tmp/nv-video-fullscreen-{width}.png")
        page.locator("#nv-video-toggle").tap()
        wait_until(page,"()=>document.querySelector('#nv-project-video').readyState>=2 && !document.querySelector('#nv-project-video').paused && document.querySelector('#nv-project-video').currentTime>0")
        page.locator("#nv-video-seek").fill("7")
        wait_until(page,"()=>document.querySelector('#nv-project-video').currentTime>=6")
        page.locator("#nv-video-fullscreen").tap()
        assert not page.evaluate("document.querySelector('.nv-project-video-wrap').classList.contains('nv-video-expanded')"),"must exit expanded mode"
        page.locator('button[data-video="./nighttime-backyard.mp4"]').tap()
        wait_until(page,"()=>document.querySelector('#nv-project-video').currentSrc.endsWith('nighttime-backyard.mp4') && document.querySelector('#nv-project-video').readyState>=2")
        assert page.evaluate("document.querySelector('.nv-project-choice.is-active').dataset.video.endsWith('nighttime-backyard.mp4')")
        page.locator('.nv-project-video-wrap').scroll_into_view_if_needed()
        page.screenshot(path=f"/tmp/nv-video-inline-{width}.png")
        ctx.close()
    browser.close()
server.shutdown()
print("PASS: 390px portrait, 320px portrait and 844px landscape")
