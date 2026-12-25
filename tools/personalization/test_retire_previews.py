import datetime as dt
import tempfile
import unittest
from pathlib import Path
import retire_previews as r

PAGE = """<html><meta name="robots" content="noindex,nofollow">
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'; form-action 'none'">
<p>Independent concept · Not the official site</p></html>"""

class RetirementTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.base=Path(self.tmp.name)
        self.root=self.base/"repo"
        self.preview=self.root/"assets"/"previews"/"sample-demo"
        self.preview.mkdir(parents=True)
        (self.preview/"index.html").write_text(PAGE)
        self.today=dt.date(2027,1,1)
        self.row={"prospect_id":"HH-1000","preview_id":"sample-demo","status":"not_interested",
                  "active_campaign":False,"open_conversation":False,"onboarding":False,
                  "identity_reviewed":True,"exit_reviewed":True,"paying_client":False}
    def tearDown(self): self.tmp.cleanup()
    def plan(self, **overrides):
        return r.make_plan([{**self.row,**overrides}],self.root,self.today)
    def test_read_only_and_archive_restore(self):
        plan=self.plan()
        self.assertEqual(len(plan["eligible"]),1)
        self.assertTrue(self.preview.exists())
        archive=r.apply_plan([self.row],plan["approval_token"],self.base/"archive",self.root,self.today)
        self.assertFalse(self.preview.exists())
        self.assertEqual((archive/"sample-demo"/"index.html").read_text(),PAGE)
        self.assertEqual(r.restore(archive,self.root),1)
        self.assertEqual((self.preview/"index.html").read_text(),PAGE)
        with self.assertRaises(ValueError): r.restore(archive,self.root)
    def test_active_and_unreviewed_hold(self):
        for change in ({"active_campaign":True},{"open_conversation":True},{"onboarding":True},
                       {"exit_reviewed":False},{"status":"interested"},{"active_campaign":None},
                       {"paying_client":True}):
            with self.subTest(change=change):
                p=self.plan(**change)
                self.assertEqual(len(p["eligible"]),0)
                self.assertEqual(len(p["held"]),1)
                self.assertTrue(self.preview.exists())
    def test_no_reply_wait_and_live_client(self):
        self.assertTrue(self.plan(status="no_reply",last_outreach_date="2026-11-03")["held"])
        self.assertTrue(self.plan(status="no_reply",last_outreach_date="2026-11-02")["eligible"])
        self.assertTrue(self.plan(status="live_client",paying_client=True)["held"])
        self.assertTrue(self.plan(status="live_client",paying_client=True,live_site_verified=True,live_site_url="https://agorangelale.github.io/demo/")["held"])
        self.assertTrue(self.plan(status="live_client",paying_client=True,live_site_verified=True,live_site_url="https://example.com/")["eligible"])
    def test_wrong_token_changed_file_and_public_archive(self):
        p=self.plan()
        with self.assertRaises(ValueError): r.apply_plan([self.row],"wrong",self.base/"archive",self.root,self.today)
        with self.assertRaises(ValueError): r.apply_plan([self.row],p["approval_token"],self.root/"archive",self.root,self.today)
        (self.preview/"index.html").write_text(PAGE+"<!-- modified -->")
        with self.assertRaises(ValueError): r.apply_plan([self.row],p["approval_token"],self.base/"archive",self.root,self.today)
        self.assertTrue(self.preview.exists())
    def test_protect_real_site_and_invalid_paths(self):
        (self.preview/"index.html").write_text("<h1>Live site</h1>")
        self.assertTrue(self.plan()["held"])
        with self.assertRaises(ValueError): self.plan(preview_id="../backflow")
        with self.assertRaises(ValueError): r.make_plan([self.row,self.row],self.root,self.today)
    def test_symlink_hold(self):
        (self.preview/"escape.html").symlink_to(self.base/"outside.html")
        self.assertTrue(self.plan()["held"])

if __name__=="__main__": unittest.main()
