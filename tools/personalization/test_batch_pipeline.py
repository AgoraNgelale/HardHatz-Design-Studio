import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import batch_pipeline as b
import personalize as p
X=json.loads((Path(__file__).parent/'example-input.json').read_text())[0]
class TestBatch(unittest.TestCase):
    def run_batch(self,rows,reviews):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            with patch.object(b,'resolve_brand',return_value=(None,'no_confirmed_website','Synthetic test')):
                r=b.stage(rows,reviews,d/'stage',d/'qa.csv')
            return r,list((d/'stage').glob('*/index.html'))
    def test_reject_review_mismatch_isolated(self):
        y=copy.deepcopy(X);y['prospect_id']='HH-9999';y['preview_id']='example-9999'
        r,f=self.run_batch([X,y],{X['prospect_id']:{'website':'https://wrong.example/','identity_reviewed':True}})
        self.assertEqual(r[0]['status'],'HOLD');self.assertTrue(r[1]['status'].startswith('STAGED'));self.assertEqual(len(f),1)
    def test_duplicate_held(self):
        r,f=self.run_batch([X,X],{});self.assertEqual(len(f),0);self.assertTrue(all(x['status']=='HOLD' for x in r))
    def test_styles(self):
        y=copy.deepcopy(X);y['brand_style']={'category':'serif','reviewed':True,'source_url':X['website']}
        m=p.render(y);self.assertIn('hh-brand-serif',m);b.qa(m,y)
        y['brand_style']['category']='bad';self.assertRaises(ValueError,p.render,y)
    def test_no_remote(self):
        self.assertRaises(ValueError,b.qa,p.render(X).replace('</body>','<img src="https://wrong.example/"></body>'),X)
    def test_live_workflow_calls_brand_resolution(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            colors={"primary":"#135B99","secondary":"#F08A24","source_url":X["website"],"evidence":"logo colors","reviewed":True}
            with patch.object(b,"resolve_brand",return_value=(colors,"auto_brand_applied","Verified logo colors")) as audit:
                result=b.stage([X],{},d/"stage",d/"qa.csv")
            audit.assert_called_once()
            self.assertEqual(result[0]["brand_status"],"auto_brand_applied")
            self.assertIn("brand-styles.css",(d/"stage"/X["preview_id"]/"index.html").read_text())
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            with patch.object(b,"resolve_brand",return_value=(None,"needs_brand_review","Ambiguous branding")):
                result=b.stage([X],{},d/"stage",d/"qa.csv")
            self.assertTrue(result[0]["status"].startswith("STAGED"))
            self.assertTrue((d/"stage"/X["preview_id"]/"index.html").exists())
    def test_inaccessible_brand_held_separately(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            with patch.object(b,"resolve_brand",return_value=(None,"unavailable_brand_review","Website unavailable")):
                result=b.stage([X],{},d/"stage",d/"qa.csv")
            self.assertEqual(result[0]["brand_status"],"fallback_brand_unclear")
            self.assertTrue(result[0]["status"].startswith("STAGED"))
            self.assertTrue((d/"stage"/X["preview_id"]/"index.html").exists())
    def test_250(self):
        rows=[]
        for i in range(250):
            q=copy.deepcopy(X);q['prospect_id']=f'HH-{9000+i}';q['preview_id']=f'test-{9000+i}';rows.append(q)
        r,f=self.run_batch(rows,{});self.assertEqual(len(f),250);self.assertTrue(all(x['status'].startswith('STAGED') for x in r),r[0])
if __name__=='__main__':unittest.main()
