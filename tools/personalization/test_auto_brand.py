import unittest
from urllib.error import HTTPError,URLError
from unittest.mock import patch
import auto_brand as a
X={"prospect_id":"HH-8000","brand":"Sample Septic","website":"https://sample.example/"}
class AutoBrandTests(unittest.TestCase):
    def test_logo_palette(self):
        audit={"status":"candidate_found","website":X["website"],"logo_candidates":[{"score":95,"image_verified":True}],"logo_palette":[{"hex":"#1368AB"},{"hex":"#EB9121"}]}
        with patch.object(a.ba,"audit",return_value=audit) as extract:
            colors,status,_=a.resolve(X)
        extract.assert_called_once()
        self.assertEqual(status,"auto_brand_applied")
        self.assertEqual(colors["primary"],"#1368AB")
        self.assertEqual(colors["secondary"],"#EB9121")
    def test_ambiguous_held(self):
        with patch.object(a.ba,"audit",return_value={"status":"candidate_found","website":X["website"],"logo_candidates":[{"score":25}],"page_palette":[{"hex":"#AF0000"}]}):
            self.assertEqual(a.resolve(X)[1],"fallback_brand_unclear")
    def test_blocked_and_registry_fallback(self):
        with patch.object(a.ba,"audit",return_value={"status":"blocked_or_unavailable"}) as fn:
            self.assertEqual(a.resolve(X)[1],"fallback_brand_unavailable")
            self.assertEqual(a.resolve({**X,"reference_kind":"registry"})[1],"no_confirmed_website")
            fn.assert_called_once()
    def test_access_diagnostics_distinguish_denial_and_connection(self):
        with patch.object(a.ba,"fetch",return_value=(b"User-agent: *\nDisallow: /","https://sample.example/robots.txt","text/plain")):
            allowed,why=a.ba.robots_decision(X["website"])
            self.assertFalse(allowed);self.assertIn("disallows",why)
        with patch.object(a.ba,"fetch",side_effect=URLError("timeout")):
            self.assertIn("connection failure",a.ba.robots_decision(X["website"])[1])
        with patch.object(a.ba,"fetch",side_effect=HTTPError(X["website"],403,"Forbidden",None,None)):
            self.assertEqual(a.ba.robots_decision(X["website"]),(False,"robots HTTP 403"))
    def test_existing_review_kept(self):
        with patch.object(a.ba,"audit") as fn:
            self.assertEqual(a.resolve({**X,"brand_palette":{"primary":"#1368AB","reviewed":True}})[1],"reviewed_existing")
            fn.assert_not_called()
    def test_registry_candidate_requires_identity(self):
        with patch.object(a.ba,"audit",return_value={"status":"candidate_found","website":X["website"],"identity_match":False}):
            self.assertEqual(a.resolve({**X,"reference_kind":"registry","_brand_website_candidate":X["website"]})[1],"fallback_brand_unclear")
if __name__=="__main__":unittest.main()
