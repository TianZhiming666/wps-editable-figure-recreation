#!/usr/bin/env python3
"""Uniformly resample a genuine WPS export, retaining its raw provenance.

No alignment, recoloring, source compositing, local smoothing or content repair
is performed. A visual audit must compare the result and the editable deck.
"""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--raw',required=True,type=Path)
    ap.add_argument('--output',required=True,type=Path)
    ap.add_argument('--width',required=True,type=int)
    ap.add_argument('--height',required=True,type=int)
    ap.add_argument('--record',type=Path)
    args=ap.parse_args()
    if args.raw.resolve()==args.output.resolve():ap.error('Keep the raw WPS export; output must be a different file')
    if min(args.width,args.height)<=0:ap.error('Target dimensions must be positive')
    with Image.open(args.raw) as im:
        im.load();w,h=im.size
        sx,sy=w/args.width,h/args.height
        # WPS may round an exported dimension by one pixel.
        if abs(w-args.width*sy)>1.01 and abs(h-args.height*sx)>1.01:
            ap.error('Raw/target aspect ratios disagree; no stretching is permitted')
        if min(sx,sy)<1:ap.error('Use a WPS export at least as large as the target; upscaling does not restore detail')
        result=im.resize((args.width,args.height),Image.Resampling.LANCZOS)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        result.save(args.output,format='PNG')
    record={'raw_wps_export':str(args.raw.resolve()),'raw_sha256':sha(args.raw),'raw_dimensions':[w,h],'normalized_png':str(args.output.resolve()),'normalized_sha256':sha(args.output),'target_dimensions':[args.width,args.height],'scale_raw_to_target':[sx,sy],'method':'uniform full-frame Lanczos resampling only','source_compositing':False,'alignment_or_warp':False,'local_repair':False,'visual_audit_required':True}
    path=args.record or args.output.with_suffix('.render-provenance.json')
    path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False))

if __name__=='__main__':main()
