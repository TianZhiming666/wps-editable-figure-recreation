#!/usr/bin/env python3
"""Rank local font candidates against one isolated raster text line.

Pillow provides a shortlist, not proof of WPS font substitution or placement.
Confirm the selected font in a WPS export before drawing all repeated labels.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def tight(mask):
    yy, xx = np.where(mask > .2)
    if not len(xx):
        raise ValueError('ROI/font contains no visible glyphs')
    return mask[yy.min():yy.max()+1, xx.min():xx.max()+1], [int(xx.min()), int(yy.min()), int(xx.max()+1), int(yy.max()+1)]


def rank(image, roi, text, font_paths, min_size=8, max_size=60):
    rgb=np.asarray(Image.open(image).convert('RGB'),dtype=np.float32)
    x0,y0,x1,y1=roi
    if not (0<=x0<x1<=rgb.shape[1] and 0<=y0<y1<=rgb.shape[0]):
        raise ValueError('ROI is outside the source image')
    crop=rgb[y0:y1,x0:x1]
    # Use the dominant exact color, never a quantized palette, as local fill.
    colors, counts=np.unique(crop.astype(np.uint8).reshape(-1,3),axis=0,return_counts=True)
    bg=colors[counts.argmax()].astype(float)
    # Either dark-on-light or light-on-dark text is a valid scientific label.
    dark=(bg-crop).mean(2)
    light=(crop-bg).mean(2)
    contrast=dark if float(dark.max()) >= float(light.max()) else light
    target, box=tight(np.clip(contrast/max(1,float(contrast.max())),0,1))
    th,tw=target.shape
    out=[]
    for path in font_paths:
        best=None
        for size in np.arange(min_size,max_size+.01,.5):
            try:
                font=ImageFont.truetype(str(path),size=float(size))
                bounds=font.getbbox(text)
                tile=Image.new('L',(max(1,bounds[2]-bounds[0])+8,max(1,bounds[3]-bounds[1])+8))
                ImageDraw.Draw(tile).text((4-bounds[0],4-bounds[1]),text,font=font,fill=255)
                candidate,_=tight(np.asarray(tile,dtype=float)/255)
            except (OSError,ValueError):
                continue
            ch,cw=candidate.shape
            dim=abs(cw-tw)/max(1,tw)+abs(ch-th)/max(1,th)
            if dim>.4:
                continue
            normalized=np.asarray(Image.fromarray((candidate*255).astype('uint8')).resize((tw,th),Image.Resampling.LANCZOS),dtype=float)/255
            overlap=float(np.minimum(target,normalized).sum()/max(1,np.maximum(target,normalized).sum()))
            score=overlap-.6*dim
            record={'path':str(path),'family':font.getname()[0],'style':font.getname()[1], 'size_px':float(size),'glyph_w':cw,'glyph_h':ch,'shape_overlap':round(overlap,4),'dimension_error':round(dim,4),'score':round(score,4),
                    'unscaled_ink_coverage':round(float(candidate.sum()),3),
                    'unscaled_ink_ratio_to_source':round(float(candidate.sum()/max(1,target.sum())),4),
                    'character_advance_px':[round(float(font.getlength(char)),3) for char in text],
                    'warning':'Overlap is normalized for shortlisting; it must not justify glyph distortion or tracking compensation.'}
            if best is None or record['score']>best['score']:
                best=record
        if best:
            out.append(best)
    ranked=sorted(out,key=lambda a:a['score'],reverse=True)[:15]
    warnings=[]
    if not ranked or ranked[0]['score'] < .35:
        warnings.append('No convincing font candidate. Check that transcription exactly matches every glyph/punctuation in the isolated ROI, then broaden font candidates. Do not treat the highest low score as a match.')
    return {'reference':str(Path(image).resolve()),'text':text,'roi':roi,'visible_glyph_box':[x0+box[0],y0+box[1],x0+box[2],y0+box[3]],'source_ink_coverage':round(float(target.sum()),3),'exact_background_rgb':[int(v) for v in bg],'candidates':ranked,'warnings':warnings,'limitation':'Shortlist only. Verify actual WPS font, internal glyph proportions, weight, counters, baseline and spacing separately for each style role. Do not fit an incorrect face with extreme tracking.'}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--image',required=True,type=Path)
    ap.add_argument('--roi',nargs=4,required=True,type=int,metavar=('X0','Y0','X1','Y1'))
    ap.add_argument('--text',required=True)
    ap.add_argument('--font',action='append',type=Path,default=[])
    ap.add_argument('--font-dir',action='append',type=Path,default=[])
    ap.add_argument('--min-size',type=float,default=8)
    ap.add_argument('--max-size',type=float,default=60)
    ap.add_argument('--output',required=True,type=Path)
    args=ap.parse_args()
    paths=set(args.font)
    for directory in args.font_dir:
        paths.update(p for p in directory.rglob('*') if p.suffix.lower() in ('.ttf','.otf','.ttc'))
    if not paths:
        ap.error('Supply --font or --font-dir for local candidate files')
    result=rank(args.image,args.roi,args.text,sorted(paths),args.min_size,args.max_size)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__': main()
