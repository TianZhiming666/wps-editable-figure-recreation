#!/usr/bin/env python3
"""Compare an isolated connector segment or dashed border in source pixel space.

Candidates only: choose a narrow ROI excluding labels, container corners and
arrowheads. Inspect arrows separately. Multiple thresholds expose AA sensitivity.
"""
from pathlib import Path
import argparse,json
import numpy as np
from PIL import Image

def patch(path,roi):
    image=np.asarray(Image.open(path).convert('RGBA'),dtype=float)
    rgb=image[:,:,:3]*(image[:,:,3:4]/255)+255*(1-image[:,:,3:4]/255)
    x0,y0,x1,y1=roi
    if not(0<=x0<x1<=rgb.shape[1]and 0<=y0<y1<=rgb.shape[0]):raise ValueError('ROI outside image')
    crop=rgb[y0:y1,x0:x1]
    colors,counts=np.unique(crop.astype('uint8').reshape(-1,3),axis=0,return_counts=True)
    bg=colors[counts.argmax()].astype(float)
    dark=(bg-crop).mean(2);light=(crop-bg).mean(2)
    contrast=dark if dark.max()>=light.max()else light
    return np.clip(contrast/max(1,float(contrast.max())),0,1)

def intervals(active):
    out=[];start=None
    for i,on in enumerate([*active,False]):
        if on and start is None:start=i
        elif not on and start is not None:out.append([start,i]);start=None
    return out

def measure(path,roi,axis,threshold):
    alpha=patch(path,roi)
    if axis=='y':alpha=alpha.T
    active=alpha.max(0)>threshold
    runs=intervals(active)
    axis_offset=roi[0]if axis=='x'else roi[1]
    transverse_offset=roi[1]if axis=='x'else roi[0]
    gaps=[b[0]-a[1]for a,b in zip(runs,runs[1:])]
    periods=[b[0]-a[0]for a,b in zip(runs,runs[1:])]
    out={'threshold':threshold,'axis':axis,'runs':[[a+axis_offset,b+axis_offset]for a,b in runs],'run_count':len(runs),'median_on_px':float(np.median([b-a for a,b in runs]))if runs else None,'median_gap_px':float(np.median(gaps))if gaps else None,'median_period_px':float(np.median(periods))if periods else None}
    if len(runs)>=5:
        starts=np.asarray([a+axis_offset for a,b in runs[1:-1]],dtype=float)
        period,phase=np.polyfit(np.arange(len(starts)),starts,1)
        out['fitted_period_px']=float(period)
        out['fitted_first_full_dash_start_px']=float(phase)
    samples=[]
    yy=np.arange(alpha.shape[0],dtype=float)
    for x in np.where(active)[0]:
        weights=alpha[:,x].copy();weights[weights<threshold]=0
        mass=weights.sum()
        if mass:samples.append([float(x+axis_offset),float((yy*weights).sum()/mass+transverse_offset),float(mass)])
    if len(samples)>=3:
        values=np.asarray(samples);keep=np.ones(len(values),dtype=bool)
        for _ in range(4):
            fit=np.polyfit(values[keep,0],values[keep,1],1,w=np.sqrt(values[keep,2]))
            errors=values[:,1]-np.polyval(fit,values[:,0]);center=np.median(errors[keep]);mad=np.median(np.abs(errors[keep]-center))
            new=np.abs(errors-center)<=max(1.0,3*1.4826*mad)
            if new.sum()<3 or np.array_equal(new,keep):break
            keep=new
        residual=values[keep,1]-np.polyval(fit,values[keep,0])
        sample_axis=np.quantile(values[keep,0],[.1,.5,.9])
        out['line_fit']={'slope':float(fit[0]),'intercept':float(fit[1]),'rms_px':float(np.sqrt((residual**2).mean())),'sample_axis_px':sample_axis.tolist(),'sample_transverse_px':np.polyval(fit,sample_axis).tolist(),'inliers':int(keep.sum())}
    return out

def compare(reference,preview,roi,axis='x',thresholds=(.35,.5,.65)):
    pairs=[]
    for t in thresholds:
        a=measure(reference,roi,axis,t);b=measure(preview,roi,axis,t)
        p={'threshold':t,'reference':a,'preview':b}
        if 'line_fit'in a and 'line_fit'in b:
            af,bf=a['line_fit'],b['line_fit'];x=np.asarray(af['sample_axis_px'])
            dy=np.polyval([bf['slope'],bf['intercept']],x)-np.polyval([af['slope'],af['intercept']],x)
            normal=dy/np.sqrt(1+af['slope']**2)
            p['line_normal_displacement_px']=normal.tolist()
        if a['median_period_px']is not None and b['median_period_px']is not None:p['period_delta_px']=b['median_period_px']-a['median_period_px']
        pairs.append(p)
    return {'reference':str(Path(reference).resolve()),'preview':str(Path(preview).resolve()),'roi':roi,'axis':axis,'measurements':pairs,'limitations':['ROI must isolate the same connector or border in both images.','Line fitting assumes a locally straight segment; curves require several local ROIs.','Run count/phase and slope changes across thresholds must be inspected; no automatic visual PASS is assigned.','Arrowhead silhouette and endpoints need separate checks.']}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--reference',required=True,type=Path);ap.add_argument('--preview',required=True,type=Path);ap.add_argument('--roi',nargs=4,type=int,required=True);ap.add_argument('--axis',choices=['x','y'],default='x');ap.add_argument('--thresholds',nargs='+',type=float,default=[.35,.5,.65]);ap.add_argument('--output',required=True,type=Path);args=ap.parse_args()
    if any(not 0<t<1 for t in args.thresholds):ap.error('thresholds must be between 0 and 1')
    r=compare(args.reference,args.preview,args.roi,args.axis,args.thresholds);args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'output':str(args.output.resolve()),'roi':args.roi,'summary':[{'threshold':p['threshold'],'reference_runs':p['reference']['run_count'],'preview_runs':p['preview']['run_count'],'reference_period_px':p['reference']['median_period_px'],'preview_period_px':p['preview']['median_period_px'],'line_normal_displacement_px':p.get('line_normal_displacement_px')}for p in r['measurements']]},ensure_ascii=False))
if __name__=='__main__':main()
