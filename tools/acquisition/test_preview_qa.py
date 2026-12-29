import unittest
from preview_qa import inspect,resolve,WIDGET_CSP,WIDGET_HELPER,WIDGET_HOME,WIDGET_SCRIPT
GOOD="""<html><head><title>Company</title><meta name="description" content="Service"><meta name="robots" content="noindex,nofollow"><meta http-equiv="Content-Security-Policy" content="connect-src 'none'; form-action 'none'"></head><body><h1>Services</h1>Not the official site<form method="dialog"></form></body></html>"""
class Tests(unittest.TestCase):
    def test_good(self):self.assertEqual(inspect(GOOD)[1],[])
    def test_live_form_and_link(self):
        self.assertIn("live form",inspect(GOOD.replace('method="dialog"','method="post"'))[1])
        self.assertIn("live contact link",inspect(GOOD+'<a href="tel:123">Call</a>')[1])
    def test_missing_protection_and_title(self):
        self.assertIn("index protection",inspect(GOOD.replace("noindex,nofollow","index"))[1])
        self.assertIn("missing title",inspect(GOOD.replace("Company",""))[1])
    def test_links(self):
        self.assertEqual(resolve("assets/previews/abc/services/index.html","../about/"),"assets/previews/abc/about/index.html")
        self.assertIsNone(resolve("assets/previews/abc/index.html","https://example.com/"))

    def test_widget_frame_isolation(self):
        valid=GOOD+'<iframe src="./review-widget.html" sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox" referrerpolicy="no-referrer"></iframe>'
        self.assertEqual(inspect(valid,WIDGET_HOME)[1],[])
        self.assertIn("unsafe review widget frame",inspect(valid.replace("allow-scripts","allow-scripts allow-same-origin"),WIDGET_HOME)[1])
    def test_widget_csp_exact(self):
        valid=GOOD.replace("connect-src 'none'; form-action 'none'",WIDGET_CSP).replace('<form method="dialog"></form>','<script src="./trustmary-frame.js?v=2"></script>')
        self.assertEqual(inspect(valid,WIDGET_HELPER)[1],[])
        self.assertIn("isolated widget CSP",inspect(valid.replace("connect-src https://*.trustmary.com","connect-src *"),WIDGET_HELPER)[1])
        self.assertIn("demo CSP",inspect(valid,"assets/previews/other/index.html")[1])
