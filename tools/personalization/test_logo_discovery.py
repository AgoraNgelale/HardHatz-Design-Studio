import unittest,base64
import logo_discovery as d
class Discovery(unittest.TestCase):
 def test_lazy_picture_and_srcset(self):
  html=b'<header><a class="logo" href="/"><picture><source srcset="/logo-1200.png 1200w, /logo-600.png 600w"><img alt="Acme logo" data-src="/logo.png" src="/placeholder.png"></picture></a></header>'
  c,_,_=d.detect(html,'https://example.com/','Acme Plumbing')
  self.assertTrue(any('logo-1200.png' in x['url'] for x in c))
 def test_inline_svg(self):
  c,b,_=d.detect(b'<header><a class="logo"><svg viewBox="0 0 32 32"><path d="M0 0 L30 30"/></svg></a></header>','https://example.com/','Acme')
  self.assertEqual(len(b),1)
  self.assertTrue(c[0]['url'].startswith('embedded:'))
 def test_unsafe_svg(self):
  self.assertIsNone(d.safe_svg_bytes(b'<svg><script>alert(1)</script></svg>'))
  self.assertIsNone(d.safe_svg_bytes(b'<svg><use href="https://example.com/x"/></svg>'))
  self.assertIsNone(d.safe_svg_bytes(b'<svg><image href="https://example.com/x.png"/></svg>'))
 def test_wordmark_dedup(self):
  h=b'<header><a class="site-title">Acme Plumbing<span>Acme Plumbing</span></a></header>'
  _,_,w=d.detect(h,'https://example.com','Acme Plumbing')
  self.assertEqual(w[0]['text'],'Acme Plumbing')
 def test_background_logo(self):
  c,_,_=d.detect(b'<header><div class="logo" style="background-image:url(/logo.webp)"></div></header>','https://example.com/','Acme')
  self.assertEqual(c[0]['url'],'https://example.com/logo.webp')
 def test_exclude_partner_badge(self):
  c,_,_=d.detect(b'<header><img alt="Kidde logo" src="/kidde.png"></header>','https://example.com','Acme')
  self.assertFalse(c)
 def test_data_uri(self):
  raw=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><path d="M0 0 L2 2"/></svg>'
  uri='data:image/svg+xml;base64,'+base64.b64encode(raw).decode()
  c,b,_=d.detect(f'<header><img class="logo" src="{uri}"></header>','https://example.com','Acme')
  self.assertEqual(next(iter(b.values()))['bytes'],raw)
if __name__=='__main__':unittest.main()
