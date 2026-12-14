#!/usr/bin/env python3
"""Fail-closed evidence and PPTX-structure gate; this does not prove visual fidelity."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest().upper()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JSON field: {key}")
            result[key] = value
        return result
    result = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    require(isinstance(result, dict), f"expected JSON object: {path}")
    return result


def nonempty(value, field):
    require(isinstance(value, str) and bool(value.strip()), f"missing {field}")
    require(not re.fullmatch(r"<.*>|TODO|TBD", value.strip(), re.I), f"placeholder {field}")
    return value.strip()


def resolve_path(value, base, field):
    value = nonempty(value, field)
    path = Path(value).expanduser()
    return (base / path).resolve() if not path.is_absolute() else path.resolve()


def png_size(path):
    from PIL import Image
    with Image.open(path) as im:
        require(im.format == "PNG", f"not a real PNG: {path}")
        im.verify()
    with Image.open(path) as im:
        im.load()
        require(min(im.size) > 0, f"empty PNG canvas: {path}")
        return im.size


def artifact(entry, name, base, expected=None):
    require(isinstance(entry, dict), f"missing artifacts.{name}")
    path = resolve_path(entry.get("path"), base, f"artifacts.{name}.path")
    require(path.is_file() and path.stat().st_size > 0, f"missing/empty {name}: {path}")
    if expected is not None:
        require(path == expected.resolve(), f"artifacts.{name}.path differs from CLI")
    recorded = nonempty(entry.get("sha256"), f"artifacts.{name}.sha256").upper()
    require(re.fullmatch(r"[0-9A-F]{64}", recorded), f"invalid {name} SHA-256")
    require(sha256(path) == recorded, f"{name} SHA-256 mismatch")
    return path


def intersection(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def union_area(boxes):
    xs = sorted({v for b in boxes for v in (b[0], b[2])})
    total = 0
    for left, right in zip(xs, xs[1:]):
        ys = sorted((b[1], b[3]) for b in boxes if b[0] < right and b[2] > left)
        end = -math.inf
        span = 0
        for low, high in ys:
            span += max(0, high - max(low, end))
            end = max(end, high)
        total += (right - left) * span
    return total


def inspect_pptx(path):
    require(zipfile.is_zipfile(path), "PPTX is not a ZIP/OOXML package")
    texts, native, pictures = [], [], []
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None, "corrupt PPTX ZIP member")
        names = set(z.namelist())
        for name in ("[Content_Types].xml", "_rels/.rels", "ppt/presentation.xml", "ppt/_rels/presentation.xml.rels"):
            require(name in names, f"PPTX lacks {name}")
        def xml(name):
            return ET.fromstring(z.read(name))
        ct = xml("[Content_Types].xml")
        require(any("presentationml.presentation.main+xml" in e.get("ContentType", "") for e in ct), "missing presentation content type")
        root_rels = xml("_rels/.rels")
        require(any(e.get("Type", "").endswith("/officeDocument") and e.get("Target", "").lstrip("/") == "ppt/presentation.xml" for e in root_rels), "invalid Office document relationship")
        pres = xml("ppt/presentation.xml")
        require(pres.tag == f"{{{NS['p']}}}presentation", "invalid presentation XML root")
        size = pres.find("p:sldSz", NS)
        require(size is not None, "missing slide dimensions")
        width, height = int(size.get("cx", 0)), int(size.get("cy", 0))
        require(min(width, height) > 0, "invalid slide dimensions")
        rels = {e.get("Id"): e for e in xml("ppt/_rels/presentation.xml.rels")}
        ids = pres.findall("p:sldIdLst/p:sldId", NS)
        require(ids, "PPTX has no slides")
        theme = {"dk1": "000000", "lt1": "FFFFFF", "dk2": "000000", "lt2": "FFFFFF"}
        if "ppt/theme/theme1.xml" in names:
            for e in xml("ppt/theme/theme1.xml").findall("a:themeElements/a:clrScheme/*", NS):
                child = next(iter(e), None)
                if child is not None:
                    theme[e.tag.rsplit("}", 1)[-1]] = child.get("lastClr") or child.get("val")
        def color(fill, fallback=None):
            if fill is None:
                return fallback
            rgb = fill.find("a:srgbClr", NS)
            scheme = fill.find("a:schemeClr", NS)
            system = fill.find("a:sysClr", NS)
            if rgb is not None:
                value = rgb.get("val")
            elif scheme is not None:
                key = scheme.get("val")
                key = {"tx1": "dk1", "bg1": "lt1", "tx2": "dk2", "bg2": "lt2"}.get(key, key)
                value = theme.get(key)
            elif system is not None:
                value = system.get("lastClr")
            else:
                return fallback
            if value and re.fullmatch(r"[0-9a-fA-F]{6}", value):
                return tuple(int(value[i:i+2], 16) for i in (0, 2, 4))
            return fallback
        def bbox(node, transform):
            xfrm = node.find("p:spPr/a:xfrm", NS)
            if xfrm is None:
                xfrm = node.find("p:xfrm", NS)
            require(xfrm is not None, "shape lacks explicit geometry; inspect it manually")
            off, ext = xfrm.find("a:off", NS), xfrm.find("a:ext", NS)
            require(off is not None and ext is not None, "shape lacks offset/extent")
            sx, sy, tx, ty = transform
            x, y = float(off.get("x", 0)) * sx + tx, float(off.get("y", 0)) * sy + ty
            w, h = float(ext.get("cx", 0)) * sx, float(ext.get("cy", 0)) * sy
            angle = math.radians(float(xfrm.get("rot", 0)) / 60000)
            rw, rh = abs(w * math.cos(angle)) + abs(h * math.sin(angle)), abs(w * math.sin(angle)) + abs(h * math.cos(angle))
            return (x + w/2-rw/2, y+h/2-rh/2, x+w/2+rw/2, y+h/2+rh/2)
        for index, sid in enumerate(ids, 1):
            rel = rels.get(sid.get(f"{{{NS['r']}}}id"))
            require(rel is not None and rel.get("TargetMode") != "External", "invalid slide relationship")
            target = rel.get("Target", "")
            part = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("ppt", target))
            slide = xml(part)
            require(slide.tag == f"{{{NS['p']}}}sld", "invalid slide XML root")
            require(slide.get("show", "1") not in ("0", "false"), "hidden slide is not accepted")
            background = color(slide.find("p:cSld/p:bg/p:bgPr/a:solidFill", NS), (255,255,255))
            require(slide.find("p:cSld/p:bg//a:blip", NS) is None, "image-backed slide background is forbidden")
            relpart = posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part)+".rels")
            srels = {e.get("Id"): e for e in xml(relpart)} if relpart in names else {}
            tree = slide.find("p:cSld/p:spTree", NS)
            require(tree is not None, "slide lacks shape tree")
            painted_boxes = []
            z_order = 0
            def walk(parent, transform=(1,1,0,0)):
                nonlocal z_order
                for node in parent:
                    tag = node.tag.rsplit("}",1)[-1]
                    if tag == "grpSp":
                        xf = node.find("p:grpSpPr/a:xfrm", NS)
                        require(xf is not None and int(xf.get("rot", 0)) == 0, "rotated/incomplete group needs explicit structure review")
                        off, ext, co, ce = (xf.find("a:"+s, NS) for s in ("off","ext","chOff","chExt"))
                        require(all(e is not None for e in (off,ext,co,ce)), "incomplete group transform")
                        require(int(ce.get("cx",0)) > 0 and int(ce.get("cy",0)) > 0, "invalid group child extent")
                        sx,sy,tx,ty=transform
                        kx,ky=int(ext.get("cx"))/int(ce.get("cx")),int(ext.get("cy"))/int(ce.get("cy"))
                        walk(node,(sx*kx,sy*ky,tx+sx*(int(off.get("x"))-kx*int(co.get("x"))),ty+sy*(int(off.get("y"))-ky*int(co.get("y")))))
                        continue
                    if tag not in ("sp","cxnSp","pic","graphicFrame"):
                        continue
                    z_order += 1
                    nv = node.find(".//p:cNvPr", NS)
                    require(nv is not None, "shape lacks nonvisual identity")
                    key = f"{index}:{nv.get('id')}"
                    require(nv.get("hidden", "0") not in ("1","true"), f"hidden shape {key}")
                    box = bbox(node,transform)
                    require(box[0] >= -1 and box[1] >= -1 and box[2] <= width+1 and box[3] <= height+1, f"off-slide shape {key}")
                    text = "".join(e.text or "" for e in node.findall(".//a:t",NS)).strip()
                    if text:
                        require(box[2]>box[0] and box[3]>box[1], f"zero-size native text {key}")
                        # A label often sits on a separate filled native panel.
                        # Resolve lower z-order fills before judging white text.
                        under_bg = background
                        cx, cy = (box[0]+box[2])/2, (box[1]+box[3])/2
                        for painted, fill_rgb in painted_boxes:
                            if painted[0] <= cx <= painted[2] and painted[1] <= cy <= painted[3]:
                                under_bg = fill_rgb
                        own_bg=color(node.find("p:spPr/a:solidFill",NS),under_bg)
                        fontref=node.find("p:style/a:fontRef",NS)
                        default=color(fontref,(0,0,0))
                        for run in node.findall(".//a:r",NS)+node.findall(".//a:fld",NS):
                            if not "".join(run.itertext()).strip():
                                continue
                            rp=run.find("a:rPr",NS)
                            # A missing run color falls back to the paragraph/default style.
                            if rp is None:
                                rp=node.find(".//a:pPr/a:defRPr",NS)
                            fill=rp.find("a:solidFill",NS) if rp is not None else None
                            if rp is not None:
                                require(rp.find("a:noFill",NS) is None, f"invisible no-fill text {key}")
                                require(float(rp.get("sz",100))>0, f"zero-size font {key}")
                            for alpha in fill.findall(".//a:alpha",NS) if fill is not None else []:
                                require(int(alpha.get("val",0))>=10000, f"transparent/nearly invisible text {key}")
                            fg=color(fill,default)
                            require(fg is not None and max(abs(a-b) for a,b in zip(fg,own_bg))>5, f"same-color/nearly invisible native text {key}")
                        texts.append({"key":key,"slide":index,"box":box,"text":text,"z_order":z_order})
                    blips=node.findall(".//a:blip",NS)
                    if tag=="pic":
                        require(len(blips)==1, f"picture {key} has missing/ambiguous image content")
                        image_rel=srels.get(blips[0].get(f"{{{NS['r']}}}embed"))
                        require(image_rel is not None and image_rel.get("TargetMode")!="External", f"picture {key} must be embedded")
                        target=image_rel.get("Target","")
                        media=target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(part),target))
                        require(media in names and z.read(media), f"picture {key} media missing")
                        pictures.append({"key":key,"slide":index,"box":box,"sha256":hashlib.sha256(z.read(media)).hexdigest().upper(),"z_order":z_order})
                    else:
                        require(not blips, f"bitmap-filled native shape {key} is forbidden")
                        txbox=node.find("p:nvSpPr/p:cNvSpPr",NS)
                        if tag=="cxnSp" or (tag=="sp" and (txbox is None or txbox.get("txBox","0") not in ("1","true"))):
                            native.append({"key":key,"slide":index,"box":box,"z_order":z_order})
                    painted_fill = color(node.find("p:spPr/a:solidFill", NS))
                    if tag == "sp" and painted_fill is not None:
                        painted_boxes.append((box, painted_fill))
            walk(tree)
        require(texts or native, "no visible native text or editable shapes/connectors")
        for picture in pictures:
            for text in texts:
                require(picture["slide"]!=text["slide"] or picture["z_order"]<text["z_order"] or intersection(picture["box"],text["box"])==0, f"picture {picture['key']} overlaps native text {text['key']}; raster-covered text is forbidden")
            require(intersection(picture["box"],(0,0,width,height)) < width*height*0.8, f"whole-slide/large semantic picture {picture['key']}")
        for index in range(1,len(ids)+1):
            boxes=[p["box"] for p in pictures if p["slide"]==index]
            require(union_area(boxes)<width*height*0.8, f"slide {index} is covered by a picture mosaic")
    return {"texts":texts,"native":native,"pictures":pictures,"width":width,"height":height}


def verify(args):
    evidence_path = (args.evidence or args.audit.parent / "audit-evidence.json").resolve()
    require(evidence_path.is_file(), f"missing structured evidence: {evidence_path}")
    evidence=read_json(evidence_path)
    require(evidence.get("schema_version")==1 and type(evidence.get("schema_version")) is int, "unsupported/missing evidence schema_version")
    nonempty(evidence.get("task_id"),"task_id")
    artifacts=evidence.get("artifacts")
    require(isinstance(artifacts,dict),"missing artifacts")
    base=evidence_path.parent
    paths={name:artifact(artifacts.get(name),name,base,expected) for name,expected in (("source",None),("png",args.png),("pptx",args.pptx),("audit",args.audit))}
    require(len(set(paths.values()))==4,"source, PNG, PPTX, audit must be separate files")
    dimensions=png_size(paths["png"])
    manifest_path=resolve_path(evidence.get("source_manifest","source-manifest.json"),base,"source_manifest")
    require(manifest_path.is_file(),"missing current source-manifest.json")
    manifest=read_json(manifest_path)
    require(resolve_path(manifest.get("source"),manifest_path.parent,"manifest.source")==paths["source"],"evidence source differs from current source manifest")
    require(str(manifest.get("source_sha256","")).upper()==sha256(paths["source"]),"current source manifest hash mismatch")
    require((manifest.get("width_px"),manifest.get("height_px"))==dimensions,"final PNG dimensions differ from source manifest")
    if "task_id" in manifest:
        require(manifest["task_id"]==evidence["task_id"],"manifest/evidence task_id mismatch")
    reference=resolve_path(manifest.get("reference_png"),manifest_path.parent,"manifest.reference_png")
    require(png_size(reference)==dimensions,"manifest reference dimensions differ")
    if "reference_png_sha256" in manifest:
        require(str(manifest["reference_png_sha256"]).upper()==sha256(reference),"reference PNG hash mismatch")
    require(evidence.get("verdict")=="PASS","evidence verdict must be exactly PASS")
    unresolved=evidence.get("unresolved")
    require(isinstance(unresolved,dict) and all(type(unresolved.get(p)) is int and unresolved[p]==0 for p in ("P0","P1")),"unresolved P0/P1 must both be integer zero")
    findings=evidence.get("findings")
    require(isinstance(findings,list),"missing structured findings")
    for item in findings:
        require(isinstance(item,dict),"finding must be an object")
        nonempty(item.get("component_id"),"finding.component_id")
        require(item.get("severity") in ("P0","P1","P2") and item.get("status") in ("resolved","open"),"invalid finding severity/status")
        require(item["severity"]=="P2" or item["status"]=="resolved","structured finding contains unresolved P0/P1")
    auditor=evidence.get("auditor")
    require(isinstance(auditor,dict),"missing independent auditor")
    for field in ("agent_id","main_agent_id","execution_id"):
        nonempty(auditor.get(field),f"auditor.{field}")
    require(auditor.get("role")=="independent" and auditor["agent_id"]!=auditor["main_agent_id"],"auditor must be an independent agent, not the main agent")
    require(str(auditor.get("report_sha256","")).upper()==sha256(paths["audit"]),"independent auditor report hash mismatch")
    report=paths["audit"].read_text(encoding="utf-8-sig")
    verdicts=re.findall(r"(?im)^\s*(?:[-*]\s*)?(?:Verdict|结论)\s*[:：]\s*(.*?)\s*$",report)
    require(len(verdicts)==1 and verdicts[0].strip().upper() in ("PASS","通过"),"audit must have exactly one explicit passing Verdict/结论 line")
    for marker,value in (("Auditor-ID",auditor["agent_id"]),("Execution-ID",auditor["execution_id"])):
        require(re.search(r"(?m)^\s*(?:[-*]\s*)?"+marker+r"\s*:\s*"+re.escape(value)+r"\s*$",report),f"audit lacks matching {marker}")
    visual=evidence.get("visual_audit")
    require(isinstance(visual,dict) and all(visual.get(k) is True for k in ("completed","reference_compared","whole_slide_checked","quantitative_gates_passed")),"missing/failed final visual-audit evidence")
    wps=evidence.get("wps")
    require(isinstance(wps,dict) and wps.get("save_verified") is True and wps.get("export_verified") is True,"missing verified WPS save/export evidence")
    structure=inspect_pptx(paths["pptx"])
    require(abs(structure["width"]/structure["height"]-dimensions[0]/dimensions[1])<0.001,"PPTX/PNG aspect ratio mismatch")
    editability=evidence.get("editability")
    require(isinstance(editability,dict) and editability.get("checked") is True and isinstance(editability.get("objects"),list),"missing editability evidence")
    known={x["key"]:x for x in structure["texts"]+structure["native"]}
    checked=set()
    for item in editability["objects"]:
        require(isinstance(item,dict) and item.get("key") in known and item.get("result")=="PASS","editability object missing/unknown/not passing")
        checked.add(item["key"])
    not_applicable=editability.get("not_applicable",[])
    require(isinstance(not_applicable,list) and all(category in ("text","shape") for category in not_applicable) and len(not_applicable)==len(set(not_applicable)),"editability.not_applicable must list distinct text/shape categories")
    for category,objects in (("text",structure["texts"]),("shape",structure["native"])):
        if objects:
            require(category not in not_applicable,f"present native {category} cannot be not_applicable")
            require(any(x["key"] in checked for x in objects),f"editability must sample native {category}")
        else:
            require(category in not_applicable,f"absent native {category} requires editability.not_applicable")
            explanations=re.findall(r"(?im)^[ \t]*(?:[-*][ \t]*)?Not-Applicable-"+category+r"[ \t]*:[ \t]*(.*?)[ \t]*$",report)
            require(len(explanations)==1,f"audit must explain Not-Applicable-{category}")
            nonempty(explanations[0],f"Not-Applicable-{category} explanation")
    assets=evidence.get("assets")
    require(isinstance(assets,list),"missing asset-purpose register (use [] for all-native)")
    require(all(isinstance(x,dict) for x in assets),"invalid asset register")
    keys=[x.get("key") for x in assets]
    require(len(keys)==len(set(keys)),"duplicate asset entries")
    require(set(keys)=={p["key"] for p in structure["pictures"]},"every PPTX picture must have exactly one asset-purpose entry")
    for picture in structure["pictures"]:
        entry=next(x for x in assets if x["key"]==picture["key"])
        require(entry.get("purpose") in ("texture","decorative_icon","complex_icon"),"pictures may only supply registered local icon/texture detail; editable text and main structure replacement is forbidden")
        require(entry.get("semantic_replacement") is False and entry.get("must_remain_editable") is False,"asset must explicitly exclude editable/semantic replacement")
        require(str(entry.get("media_sha256","")).upper()==picture["sha256"],"asset embedded-media SHA-256 mismatch")
        require(str(entry.get("source_sha256","")).upper()==sha256(paths["source"]),"asset source hash mismatch")
        crop=entry.get("source_crop")
        require(isinstance(crop,list) and len(crop)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in crop),"asset source_crop must contain four finite pixel coordinates")
        require(0<=crop[0]<crop[2]<=dimensions[0] and 0<=crop[1]<crop[3]<=dimensions[1],"asset source_crop outside reference")
        nonempty(entry.get("non_editable_detail"),"asset.non_editable_detail")
    return structure


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--png",required=True,type=Path)
    parser.add_argument("--pptx",required=True,type=Path)
    parser.add_argument("--audit",required=True,type=Path)
    parser.add_argument("--evidence",type=Path,help="Default: audit-evidence.json beside --audit")
    args=parser.parse_args()
    try:
        structure=verify(args)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,zipfile.BadZipFile,ET.ParseError,ImportError) as exc:
        print(f"FAIL: {exc}")
        return 1
    print(f"PASS: hash-bound evidence and PPTX structure ({len(structure['texts'])} native text, {len(structure['native'])} native shapes/connectors, {len(structure['pictures'])} registered pictures).")
    print("Evidence/structure checks only; this program does not prove visual equivalence, WPS provenance, or auditor identity.")
    return 0


if __name__=="__main__":
    sys.exit(main())
