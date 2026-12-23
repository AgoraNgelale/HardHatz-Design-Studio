#!/usr/bin/env python3
"""Build a reusable A-A-inspired service website from an editable JSON profile."""
import argparse, html, json, shutil
from pathlib import Path
from string import Template
ROOT=Path(__file__).resolve().parent
def build(config_path, output):
    cfg=json.loads(config_path.read_text())
    kind=cfg["template"]
    if kind not in ("backflow","septic"): raise ValueError("Unknown template")
    master=ROOT/kind
    cfg["brand_upper"]=cfg["brand"].upper()
    cfg["descriptor_upper"]=cfg["descriptor"].upper()
    markup=Template((ROOT/"layout.html").read_text()).substitute({k:html.escape(v,quote=True) for k,v in cfg.items() if isinstance(v,str)})
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(markup,encoding="utf-8")
    for file in ("styles.css","script.js","assets/hero.webp"):
        source=master/file
        target=output.parent/file
        if source.resolve()!=target.resolve() and not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--config",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.config:
        if args.output is None: parser.error("--output required with --config")
        build(args.config,args.output)
    else:
        for kind in ("backflow","septic"):
            build(ROOT/kind/"business.json",ROOT/kind/"index.html")
