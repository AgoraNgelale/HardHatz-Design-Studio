import html, json, re, unittest, sys, tempfile
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import seo_pages
ROOT=Path(__file__).resolve().parent
SITE=ROOT.parents[1]
class Audit(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=[];self.links=[];self.meta=[];self.h1=0;self.forms=[];self.title="";self.in_title=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if a.get('id'):self.ids.append(a['id'])
        if tag=='h1':self.h1+=1
        if tag=='meta':self.meta.append(a)
        if tag=='form':self.forms.append(a)
        if tag=='title':self.in_title=True
        if tag in ('a','link','script','img'):
            if a.get('href') or a.get('src'):self.links.append(a.get('href') or a.get('src'))
    def handle_endtag(self,tag):
        if tag=='title':self.in_title=False
    def handle_data(self,data):
        if self.in_title:self.title+=data
def audit_file(path):
    a=Audit();a.feed(path.read_text());return a
class SEOTests(unittest.TestCase):
    def test_existing_deployment(self):
        sites=list(ROOT.glob('*/index.html'))+list((SITE/'assets/previews').glob('*/index.html'))
        self.assertGreaterEqual(len(sites),2)
        total=0; service_count=0
        for home in sites:
            paths=list(home.parent.rglob('index.html'))
            titles=set()
            for path in paths:
                with self.subTest(path=path):
                    a=audit_file(path)
                    self.assertEqual(a.h1,1);self.assertEqual(len(a.ids),len(set(a.ids)))
                    self.assertTrue(a.title);self.assertNotIn(a.title,titles);titles.add(a.title)
                    self.assertIn({'name':'robots','content':'noindex,nofollow'},a.meta)
                    self.assertTrue(any(m.get('name')=='description' and m.get('content') for m in a.meta))
                    self.assertTrue(a.forms and all(f.get('method')=='dialog' and not f.get('action') for f in a.forms))
                    for u in a.links:
                        p=urlsplit(u)
                        if p.scheme:
                            self.assertNotIn(p.scheme,('tel','mailto','javascript'));continue
                        if p.netloc:continue
                        target=path.parent/unquote(p.path) if p.path else path
                        if target.is_dir():target=target/'index.html'
                        self.assertTrue(target.is_file(),f'{path}: missing {u}')
                        if p.fragment and target.suffix=='.html':
                            self.assertIn(unquote(p.fragment),audit_file(target).ids,f'{path}: missing fragment {u}')
                    total+=1
            service_count+=len(list((home.parent/'services').glob('*/index.html')))
            self.assertEqual(len(paths),6+len(seo_pages.extract(home.read_text())['services']))
        print(f'Checked {len(sites)} sites, {total} HTML pages, {service_count} detail pages.')
    def test_generation_idempotency(self):
        for kind in ('backflow','septic'):
            home=ROOT/kind/'index.html'
            first=seo_pages.generate(home.read_text());second=seo_pages.generate(first['index.html'])
            self.assertEqual(first,second)
if __name__=='__main__':unittest.main()
