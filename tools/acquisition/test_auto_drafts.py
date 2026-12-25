import unittest,copy
from auto_drafts import compose,PREVIEW_BASE
def row():
    return {"id":"HH-TEST","status":"staged","verification":"valid","verification_email":"office@example.net","email":"office@example.net","company":"Example Septic","qualification":{"screen":"soft"},"preview_url":PREVIEW_BASE+"example-septic/","profile":{"prospect_id":"HH-TEST","brand":"Example Septic","preview_id":"example-septic","about_source":"https://example.com/about","area_short":"Example City","area_source":"https://example.com/contact","services":[{"name":"Septic tank pumping","source":"https://example.com/services"}]}}
def check(*a):return {"passed":True,"pages":8}
class TestDraft(unittest.TestCase):
    def test_factual_draft(self):
        d,q=compose(row(),"Business mailing address",check,set())
        self.assertTrue(d["body"].startswith("Hey Example Septic team,"))
        self.assertIn("septic tank pumping in Example City",d["opening"])
        self.assertNotIn("Example Septic",d["opening"])
        self.assertIn('>here</a>',d["body_html"])
        self.assertIn("Reply STOP",d["body"])
    def test_gate(self):
        for change in ({"verification":"unknown"},{"preview_url":PREVIEW_BASE+"wrong/"},{"verification_email":"wrong@example.net"},{"qualification":None}):
            r=row();r.update(change)
            with self.assertRaises(ValueError):compose(r,"Address",check,set())
    def test_missing_evidence(self):
        r=row();r["profile"]["services"][0]["source"]=""
        with self.assertRaises(ValueError):compose(r,"Address",check,set())
    def test_failed_qa(self):
        with self.assertRaises(ValueError):compose(row(),"Address",lambda *a:{"passed":False},set())
