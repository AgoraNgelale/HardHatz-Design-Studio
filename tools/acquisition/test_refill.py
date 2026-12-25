import copy,json,tempfile,unittest,sys
from pathlib import Path
from unittest.mock import patch
import refill as r
import providers as p
sys.path.insert(0,str(r.ROOT/"tools"/"personalization"))
import batch_pipeline

CONFIG={"target":300,"markets":["Sample,California,United States"],"daily_maps_cap":2,"daily_verification_cap":2,"max_sites_per_run":2}
def sample(id,**kwargs):
    return {"company":f"Example Backflow {id}","niche":"backflow","city":"Sample","state":"CA","email":f"info{id}@example.net",**kwargs}
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name)/"state"
    def tearDown(self):self.tmp.cleanup()
    def test_dedup_protects_scheduled_and_exited(self):
        state=r.blank()
        self.assertEqual(r.add(state,sample(1,status="scheduled")),"added")
        self.assertEqual(r.add(state,sample(2,email="info1@example.net",status="candidate")),"duplicate")
        self.assertEqual(len(state["rows"]),1)
        self.assertEqual(state["rows"][0]["status"],"scheduled")
        state["rows"][0]["status"]="opted_out"
        r.add(state,sample(3,email="info1@example.net"))
        self.assertEqual(state["rows"][0]["status"],"opted_out")
    def test_full_queue_never_calls_providers(self):
        with r.Store(self.folder) as st:
            for i in range(300):r.add(st.state,sample(i,status="ready"))
            with patch.object(p,"maps_query") as maps,patch.object(p,"bulko_verify") as verify,patch.object(p,"inspect_site") as inspect:
                a=r.cycle(st,CONFIG,True,2,2,2)
                self.assertEqual(a["summary"]["gap"],0)
                for fn in (maps,verify,inspect):fn.assert_not_called()
    def test_registry_qualification_does_not_exclude_missing_sites(self):
        self.assertEqual(r.initial_registry_status("backflow", "", "info@example.net"), "source_review")
        self.assertEqual(r.initial_registry_status("septic", "https://example.net", ""), "candidate")
        self.assertEqual(r.initial_registry_status("septic", "", ""), "source_review")
        self.assertEqual(r.initial_registry_status("", "https://example.net", "info@example.net"), "expansion_review")
    def test_export_prioritizes_published_contact_without_dropping_failures(self):
        with r.Store(self.folder) as st:
            r.add(st.state,{"company":"Example A","niche":"backflow","status":"source_review"})
            r.add(st.state,{"company":"Example B","niche":"backflow","status":"source_review","email":"office@example.net","review_note":"Website unavailable; manual review"})
            r.add(st.state,{"company":"Example C","niche":"septic","status":"source_review","email":"help@example.net"})
            r.export_review(st)
            names=[x["company"] for x in json.loads((self.folder/"review-packet.json").read_text())]
            self.assertEqual(names,["Example B","Example C","Example A"])
    def test_dry_run_no_calls(self):
        with r.Store(self.folder) as st:
            with patch.object(p,"maps_query") as maps:
                self.assertEqual(r.cycle(st,CONFIG)["summary"]["gap"],300);maps.assert_not_called()
    def test_refill_queries_unique_and_daily_cap(self):
        response={"status_code":20000,"cost":0.002,"tasks":[{"status_code":20000,"result":[{"items":[{"type":"maps_search","title":"Example Backflow","place_id":"fake123","url":"https://example.com","phone":"+12025550130","address_info":{"city":"Sample","region":"CA","country_code":"US"}}]}]}]}
        with r.Store(self.folder) as st:
            with patch.object(p,"maps_query",return_value=response) as maps:
                a=r.cycle(st,CONFIG,True,10,0,0)
                self.assertEqual(maps.call_count,2)
                self.assertEqual(len(st.state["rows"]),1)
                self.assertEqual(a["summary"]["ready"],0)
                r.cycle(st,CONFIG,True,10,0,0)
                self.assertEqual(maps.call_count,2)
    def test_failed_external_post_not_retried(self):
        with r.Store(self.folder) as st:
            with patch.object(p,"maps_query",side_effect=TimeoutError) as maps:
                r.cycle(st,CONFIG,True,2,0,0)
                self.assertEqual(maps.call_count,1)
                self.assertIn("backflow|Sample,California,United States",st.state["queries"])
                self.assertNotIn("backflow|Sample,California,United States",[x["key"] for x in r.plan(st.state,CONFIG)["next_queries"]])
    def test_non_valid_never_staged_and_hold_suppression(self):
        with r.Store(self.folder) as st:
            r.add(st.state,sample(1,status="reviewed"))
            with patch.object(p,"bulko_verify",return_value="suppressed"):
                a=r.cycle(st,CONFIG,True,0,1,0)
                self.assertEqual(a["summary"]["by_status"]["opted_out"],1)
                self.assertEqual(a["summary"]["ready"],0)
    def test_source_gate_and_real_generator(self):
        with r.Store(self.folder) as st:
            profile=copy.deepcopy(json.loads((r.ROOT/"tools/personalization/example-input.json").read_text())[0])
            r.add(st.state,{"company":profile["brand"],"niche":"backflow","city":"Sample","state":"CA","status":"source_review"})
            row=st.state["rows"][0];profile["prospect_id"]=row["id"]
            review={"id":row["id"],"approved":True,"identity_reviewed":True,"relevant_business":True,
                    "public_business_contact_reviewed":True,"email":"office@example.net","email_source":"https://example.net/contact","profile":profile,
                    "independent_business_reviewed":True,"certification_reviewed":True,"ownership_source":"https://example.net/about","certification_source":"https://example.gov/registry"}
            with self.assertRaises(ValueError):r.review(st,[{**review,"public_business_contact_reviewed":False}])
            with self.assertRaises(ValueError):r.review(st,[{**review,"certification_reviewed":False}])
            r.review(st,[review])
            with patch.object(p,"bulko_verify",return_value="valid"),patch.object(batch_pipeline,"resolve_brand",return_value=(None,"no_confirmed_website","Synthetic test")):
                a=r.cycle(st,CONFIG,True,0,1,0)
            self.assertEqual(a["results"]["staged"],1)
            self.assertEqual(row["status"],"staged")
            self.assertTrue((self.folder/"staged_previews"/profile["preview_id"]/"index.html").is_file())
            with self.assertRaises(ValueError):r.mark_ready(st,[{"id":row["id"]}],"Sample address")
            r.mark_ready(st,[{"id":row["id"],"visual_reviewed":True,"published_verified":True,"copy_reviewed":True,
                              "preview_url":row["preview_url"],"personalized_opening":"I saw your example service information."}],"Sample address")
            self.assertEqual(r.stats(st.state)["ready"],1)
            self.assertIn("Reply STOP",row["draft"]["body"])
            r.lifecycle(st,[{"id":row["id"],"status":"scheduled","reviewed":True}])
            self.assertEqual(r.stats(st.state)["ready"],0)
    def test_reuse_existing_verification_after_reset(self):
        with r.Store(self.folder) as st:
            profile=copy.deepcopy(json.loads((r.ROOT/"tools/personalization/example-input.json").read_text())[0])
            r.add(st.state,{"company":profile["brand"],"niche":"backflow","status":"source_review","email":"office@example.net","verification":"valid","verification_email":"office@example.net","verified_at":"2026-12-25"})
            row=st.state["rows"][0];profile["prospect_id"]=row["id"]
            review={"id":row["id"],"approved":True,"identity_reviewed":True,"relevant_business":True,"public_business_contact_reviewed":True,
                    "email":"office@example.net","email_source":"https://example.net/contact","profile":profile,
                    "independent_business_reviewed":True,"certification_reviewed":True,"ownership_source":"https://example.net/about","certification_source":"https://example.gov/registry"}
            r.review(st,[review])
            self.assertEqual(row["status"],"verified")
            with patch.object(p,"bulko_verify") as verify,patch.object(batch_pipeline,"resolve_brand",return_value=(None,"no_confirmed_website","Synthetic test")):
                r.cycle(st,CONFIG,True,0,1,0)
                verify.assert_not_called()
    def test_practical_qualification_accepts_public_roster_without_current_license_claim(self):
        review={"screening_standard":"practical_volume_first","apparent_independent":True,"relevant_business":True,"public_business_contact_reviewed":True,"ownership_source":"https://example.gov/list","certification_source":"https://example.gov/list","certification_reviewed":False}
        result=r.qualification(review)
        self.assertTrue(result["apparent_independent"])
        self.assertFalse(result["certification_reviewed"])
        with self.assertRaises(ValueError):r.qualification({**review,"apparent_independent":False})
    def test_contact_extraction(self):
        html='<title>Example Testing</title><p>We offer backflow tests. Contact office@example.net</p><script>hidden@other.com</script><a href="mailto:info@example.net">Contact us</a>'
        x=p.extract_contacts("https://example.net",html)
        self.assertEqual(set(x["emails"]),{"office@example.net","info@example.net"})
        self.assertNotIn("hidden@other.com",x["emails"])
    def test_suppression_fails_closed(self):
        with patch.dict("os.environ",{"BULKO_API_KEY":"mock"}),patch.object(p,"json_request",return_value={"success":True}):
            with self.assertRaises(ValueError):p.bulko_verify("office@example.net")
        with patch.dict("os.environ",{"BULKO_API_KEY":"mock"}),patch.object(p,"json_request",return_value={"success":True,"suppressed":True}) as call:
            self.assertEqual(p.bulko_verify("office@example.net"),"suppressed")
            self.assertEqual(call.call_count,1)
if __name__=="__main__":unittest.main()
