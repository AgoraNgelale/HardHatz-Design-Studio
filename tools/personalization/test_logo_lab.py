import json,tempfile,unittest
from pathlib import Path
import logo_lab as l
from PIL import Image
class TestLogoLab(unittest.TestCase):
    def test_features(self):
        r=dict(brand="Acme Plumbing",asset_url="https://example.com/acme-logo.png",ocr_text="ACME PLUMBING",dom_score=99,width=400,height=100,transparent_share=.4,evidence="header logo",dominant_brand_ink=[{}])
        f=l.features(r);self.assertEqual(f["ocr_match"],1);self.assertEqual(f["explicit_logo"],1);self.assertEqual(f["horizontal"],1)
    def test_colors(self):
        img=Image.new("RGBA",(60,30),"#123456");self.assertTrue(l.pixel_palette(img))
    def test_small_real_set_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):l.train([],Path(tmp)/"unused.json")
    def test_synthetic_training_and_rank(self):
        # Artificial fixtures only; the resulting score is not evidence of real-world quality.
        rows=[]
        for n in range(32):
            for label in (0,1):
                row={"prospect_id":str(n),"label":label,"features":{k:float(label) for k in l.FEATURES}}
                rows.append(row)
        with tempfile.TemporaryDirectory() as t:
            output=Path(t)/"fixture-model.json";result=l.train(rows,output)
            self.assertEqual(result["training_companies"]+result["holdout_companies"],32)
            self.assertGreaterEqual(result["company_top1_precision"],.9)
            ranked=l.rank(output,rows);self.assertEqual(ranked[0]["label"],1)
    def test_label_import(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=p/"a.json";b=p/"review.csv";out=p/"out.json"
            a.write_text(json.dumps([{"prospect_id":"HH-1234","asset_url":"https://example.com/logo.png","features":{"dom_score":1},"label":None}]))
            b.write_text("prospect_id,asset_url,label,font_style,motif,notes\nHH-1234,https://example.com/logo.png,1,sans,water,verified\n")
            self.assertEqual(l.apply_labels(a,b,out),1)
            self.assertEqual(json.loads(out.read_text())[0]["font_style_reviewed"],"sans")
if __name__=="__main__":unittest.main()
