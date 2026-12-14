#!/usr/bin/env python3
"""Measure candidate cumulative glyph drift in one isolated single-line ROI.

Column runs are candidates, not OCR. If run counts differ, or glyphs touch,
inspect the source/export manually instead of forcing a character assignment.
"""
from __future__ import annotations
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image

def ink_profile(path,roi,core_threshold=.5):
    rgba=np.asarray(Image.open(path).convert('RGBA'),dtype=float)
    rgba[:,:,:3]=rgba[:,:,:3]*(rgba[:,:,3:4]/255)+255*(1-rgba[:,:,3:4]/255)
    x0,y0,x1,y1=roi
    if not(0<=x0<x1<=rgba.shape[1]and 0<=y0<y1<=rgba.shape[0]):raise ValueError('ROI outside image')
    crop=rgba[y0:y1,x0:x1,:3]
    colors,counts=np.unique(crop.astype('uint8').reshape(-1,3),axis=0,return_counts=True)
    bg=colors[counts.argmax()].astype(float)
    dark=(bg-crop).mean(2);light=(crop-bg).mean(2)
    contrast=dark if dark.max()>=light.max()else light
    alpha=np.clip(contrast/max(1,float(contrast.max())),0,1)
    active=alpha.max(0)>core_threshold
    runs=[];start=None
    for x,value in enumerate([*active,False]):
        if value and start is None:start=x
        elif not value and start is not None:
            a=alpha[:,start:x];mass=float(a.sum())
            if mass>.3:
                yy,xx=np.indices(a.shape)
                runs.append({'x0':x0+start,'x1':x0+x,'ink':round(mass,4),'centroid_x':float(x0+start+(xx*a).sum()/mass),'centroid_y':float(y0+(yy*a).sum()/mass)})
            start=None
    return {'background_rgb':[int(v)for v in bg],'runs':runs}

def compare(reference,preview,roi,tolerance=2,core_threshold=.5):
    ref=ink_profile(reference,roi,core_threshold);out=ink_profile(preview,roi,core_threshold)
    report={'reference':str(Path(reference).resolve()),'preview':str(Path(preview).resolve()),'roi':roi,'reference_profile':ref,'preview_profile':out,'tolerance_px':tolerance,'core_threshold':core_threshold,'interpretation':'Candidate glyph-column runs only; verify correspondence visually and compare several core thresholds to distinguish antialiasing from cumulative drift.'}
    if len(ref['runs'])!=len(out['runs'])or len(ref['runs'])<2:
        report['status']='NEEDS_CORRESPONDENCE_REVIEW';return report
    delta=np.array([b['centroid_x']-a['centroid_x']for a,b in zip(ref['runs'],out['runs'])])
    slope,intercept=np.polyfit(np.arange(len(delta)),delta,1)
    report.update({'run_count':len(delta),'centroid_dx_px':[round(float(v),4)for v in delta],'max_absolute_centroid_dx_px':round(float(np.abs(delta).max()),4),'drift_px_per_run':round(float(slope),5),'fitted_end_minus_start_px':round(float(slope*(len(delta)-1)),4),'anchor_offset_px':round(float(intercept),4),'integrated_ink_ratio':round(sum(r['ink']for r in out['runs'])/max(.001,sum(r['ink']for r in ref['runs'])),4),'status':'MEASURED_DRIFT_REVIEW'if float(np.abs(delta).max())>tolerance else'WITHIN_ABSOLUTE_CANDIDATE_TOLERANCE'})
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--reference',required=True,type=Path);ap.add_argument('--preview',required=True,type=Path);ap.add_argument('--roi',nargs=4,type=int,required=True);ap.add_argument('--tolerance',type=float,default=2);ap.add_argument('--core-threshold',type=float,default=.5);ap.add_argument('--output',required=True,type=Path);args=ap.parse_args()
    if not 0 < args.core_threshold < 1:ap.error('--core-threshold must be between 0 and 1')
    r=compare(args.reference,args.preview,args.roi,args.tolerance,args.core_threshold)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(r,ensure_ascii=False))
if __name__=='__main__':main()
