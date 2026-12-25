import copy, json, re, tempfile, unittest
from pathlib import Path
from html.parser import HTMLParser
import personalize as p

PROFILES=json.loads((Path(__file__).parent/"example-input.json").read_text())

class Check(HTMLParser):
    def __init__(self): super().__init__(); self.cards=0;self.links=[];self.scripts=[];self.forms=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="article" and "service-card" in a.get("class","").split():self.cards+=1
        if tag=="a":self.links.append(a.get("href",""))
        if tag=="script":self.scripts.append(a.get("src",""))
        if tag=="form":self.forms.append(a)

class TestPipeline(unittest.TestCase):
    def test_all_pilot_pages(self):
        for profile in PROFILES:
            with self.subTest(profile=profile["brand"]):
                markup=p.render(profile); h=Check();h.feed(markup)
                self.assertEqual(h.cards,len(profile["services"]))
                self.assertIn(p.ESC(profile["brand"]),markup)
                self.assertIn("noindex,nofollow",markup)
                self.assertEqual(markup.count('class="trust-icon trust-badge-icon'),4)
                self.assertIn('class="trust-motion-toggle"',markup)
                self.assertNotIn("Sample business details",markup)
                self.assertIn("Not the official site",markup)
                self.assertIn("connect-src 'none'",markup)
                self.assertFalse(any(v.startswith("tel:") for v in h.links))
                self.assertTrue(all(f.get("method")=="dialog" for f in h.forms))
                self.assertTrue(all(x.startswith("../../templates/") for x in h.scripts))
    def test_service_phone_ctas(self):
        profile=copy.deepcopy(PROFILES[0])
        profile["phone"]={"tel":"+15552345678","display":"(555) 234-5678","source_url":"https://example.com/"}
        markup=p.render(profile)
        cards=re.findall(r'<article class="service-card[^"]*">.*?</article>',markup,re.S)
        for card in cards:
            self.assertEqual(card.count('class="service-phone"'),1)
            self.assertIn('class="service-phone" data-demo-phone',card)
            self.assertLess(card.index('class="service-phone"'),card.index('class="text-btn" data-book'))
            self.assertIn('(555) 234-5678',card)
        self.assertNotIn('tel:', markup)
        self.assertEqual(p.service_phone.apply(markup),markup)
        del profile["phone"]
        self.assertNotIn('class="service-phone"',p.render(profile))

    def test_service_photo_selection(self):
        profile=copy.deepcopy(PROFILES[0])
        markup=p.render(profile)
        data=p.seo_pages.extract(markup)
        self.assertEqual([svc["slot"] for svc in data["services"]],["5","6","7"])
        pages=p.seo_pages.generate(markup)
        for svc in data["services"]:
            detail=pages["services/"+svc["slug"]+"/index.html"]
            self.assertIn('seo-photo service-photo photo-'+svc["slot"]+'"',detail)
            self.assertIn(p.ESC(svc["alt"]),detail)
        self.assertEqual(p.render(profile),markup)
        self.assertNotIn("service-photos-2",p.render(PROFILES[2]))
        self.assertIn("service-photos-2",markup)

    def test_rejects_unsafe(self):
        for key,val in [("preview_id","../../escape"),("website","javascript:alert(1)"),("services",[]),("reviews",[{}])]:
            x=copy.deepcopy(PROFILES[0]);x[key]=val
            with self.assertRaises(ValueError):p.render(x)
    def test_reviewed_brand_theme(self):
        x=copy.deepcopy(PROFILES[0]);x["brand_palette"]={"primary":"#0C246C","secondary":"#CC000C","source_url":"https://example.com/logo.png","reviewed":True}
        markup=p.render(x);self.assertIn("brand-styles.css",markup);self.assertIn("--hh-c-",markup)
        x["brand_palette"]["reviewed"]=False
        with self.assertRaises(ValueError):p.render(x)
    def test_approved_owner_portrait(self):
        x=copy.deepcopy(PROFILES[0])
        x["owner_portrait"]={"approved":True,"name":"Test Owner","filename":"owner-photo.webp","source_url":"https://example.com/about"}
        markup=p.render(x)
        self.assertIn('data-hh-owner-approved="true"',markup)
        self.assertIn('data-hh-owner-name="Test Owner"',markup)
        self.assertIn('data-hh-owner-portrait="owner-photo.webp"',markup)
        self.assertIn('data-hh-owner-portrait="owner-photo.webp"',p.seo_pages.generate(markup)["about/index.html"])
        for change in ({"approved":False},{"filename":"../owner-photo.webp"},{"filename":"https://example.com/photo.jpg"}):
            y=copy.deepcopy(x); y["owner_portrait"].update(change)
            with self.assertRaises(ValueError):p.render(y)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); batch=root/"batch.json"; batch.write_text(json.dumps([x]))
            with self.assertRaises(ValueError):p.run(batch,root/"output",root/"report.csv")

    def test_escape(self):
        x=copy.deepcopy(PROFILES[0]);x["brand"]='<script>alert(1)</script>'
        self.assertIn("&lt;script&gt;",p.render(x))
    def test_bulk(self):
        rows=[]
        for i in range(250):
            x=copy.deepcopy(PROFILES[i%len(PROFILES)]);x["preview_id"]=f"test-row-{i:04}";x["prospect_id"]=f"HH-{i+9000:04}";rows.append(x)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);batch=root/"batch.json";batch.write_text(json.dumps(rows));p.run(batch,root/"output",root/"report.csv")
            self.assertEqual(len(list((root/"output").glob("*/index.html"))),250)
    def test_duplicate_rejected_without_partial_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);batch=root/"batch.json";batch.write_text(json.dumps([PROFILES[0],PROFILES[0]]))
            with self.assertRaises(ValueError):p.run(batch,root/"output",root/"report.csv")
            self.assertFalse((root/"output").exists())

if __name__=="__main__":unittest.main()
