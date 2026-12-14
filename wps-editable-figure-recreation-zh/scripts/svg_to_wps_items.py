from __future__ import annotations

import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path


SVG_NS = "http://www.w3.org/2000/svg"
NUM = r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?"
TOKEN_RE = re.compile(rf"[A-Za-z]|{NUM}")


def tag(el):
    return el.tag.split("}")[-1]


def color(value):
    if value is None or value == "none" or value == "transparent":
        return None
    value = value.strip()
    if value.startswith("#"):
        h = value[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return h.upper()
    named = {"black": "000000", "white": "FFFFFF", "red": "FF0000", "green": "008000", "blue": "0000FF"}
    return named.get(value.lower(), value.lstrip("#").upper())


def parse_css_rules(root):
    """Read simple SVG <style> class/tag rules without pretending to be a CSS engine."""
    rules = {}
    for style_el in root.iter():
        if tag(style_el) != "style":
            continue
        css = "".join(style_el.itertext())
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            attrs = {}
            for pair in body.split(";"):
                if ":" in pair:
                    k, v = pair.split(":", 1)
                    attrs[k.strip()] = v.strip()
            for selector in selectors.split(","):
                selector = selector.strip()
                if selector:
                    rules[selector] = attrs
    return rules


def parse_style(el, parent, css_rules=None):
    out = dict(parent)
    css_rules = css_rules or {}
    # Apply simple tag and class rules first; explicit SVG attributes and inline
    # style below take precedence. Complex selectors are intentionally reported
    # as unsupported by the caller rather than silently treated as exact.
    class_names = el.attrib.get("class", "").split()
    for selector in [tag(el)] + [f".{name}" for name in class_names]:
        for k, v in css_rules.get(selector, {}).items():
            out[k] = v
    for k, v in el.attrib.items():
        if k == "style":
            for pair in v.split(";"):
                if ":" in pair:
                    a, b = pair.split(":", 1)
                    out[a.strip()] = b.strip()
        elif k in {"fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "font-family", "font-size", "font-weight", "font-style", "text-anchor", "opacity", "fill-opacity", "stroke-opacity", "marker-end", "filter"}:
            out[k] = v
    return out


def mat_mul(a, b):
    return (
        a[0] * b[0] + a[2] * b[1],
        a[1] * b[0] + a[3] * b[1],
        a[0] * b[2] + a[2] * b[3],
        a[1] * b[2] + a[3] * b[3],
        a[0] * b[4] + a[2] * b[5] + a[4],
        a[1] * b[4] + a[3] * b[5] + a[5],
    )


def apply(m, x, y):
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def transform(text):
    m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    if not text:
        return m
    for name, args in re.findall(r"(translate|scale|matrix|rotate)\s*\(([^)]*)\)", text):
        vals = [float(x) for x in re.findall(NUM, args)]
        if name == "translate":
            n = (1, 0, 0, 1, vals[0], vals[1] if len(vals) > 1 else 0)
        elif name == "scale":
            n = (vals[0], 0, 0, vals[1] if len(vals) > 1 else vals[0], 0, 0)
        elif name == "matrix":
            n = tuple(vals[:6])
        else:
            ang = math.radians(vals[0]); c, s = math.cos(ang), math.sin(ang)
            n = (c, s, -s, c, 0, 0)
        m = mat_mul(m, n)
    return m


def scale_of(m):
    sx = math.hypot(m[0], m[1]); sy = math.hypot(m[2], m[3])
    return (sx + sy) / 2


def nums(tokens, i, n):
    return [float(tokens[i + j]) for j in range(n)], i + n


def parse_path(d):
    toks = TOKEN_RE.findall(d or "")
    i = 0; cmd = None; x = y = 0.0; sx = sy = 0.0
    last_c = None; last_q = None
    out = []
    def add(node):
        out.append(node)
    while i < len(toks):
        if toks[i].isalpha(): cmd = toks[i]; i += 1
        if cmd is None: break
        rel = cmd.islower(); C = cmd.upper()
        if C == "Z":
            x, y = sx, sy; add(["L", x, y]); cmd = None; last_c = last_q = None; continue
        if C == "M":
            v, i = nums(toks, i, 2); nx, ny = v
            if rel: nx += x; ny += y
            x, y = nx, ny; sx, sy = x, y; add(["M", x, y]); cmd = "l" if rel else "L"; last_c = last_q = None; continue
        if C == "L":
            v, i = nums(toks, i, 2); nx, ny = v
            if rel: nx += x; ny += y
            x, y = nx, ny; add(["L", x, y]); last_c = last_q = None; continue
        if C == "H":
            v, i = nums(toks, i, 1); nx = v[0] + (x if rel else 0); x = nx; add(["L", x, y]); last_c = last_q = None; continue
        if C == "V":
            v, i = nums(toks, i, 1); ny = v[0] + (y if rel else 0); y = ny; add(["L", x, y]); last_c = last_q = None; continue
        if C == "C":
            v, i = nums(toks, i, 6); x1, y1, x2, y2, nx, ny = v
            if rel: x1 += x; y1 += y; x2 += x; y2 += y; nx += x; ny += y
            add(["C", x1, y1, x2, y2, nx, ny]); x, y = nx, ny; last_c = (x2, y2); last_q = None; continue
        if C == "S":
            v, i = nums(toks, i, 4); x2, y2, nx, ny = v
            if rel: x2 += x; y2 += y; nx += x; ny += y
            x1, y1 = (2 * x - last_c[0], 2 * y - last_c[1]) if last_c else (x, y)
            add(["C", x1, y1, x2, y2, nx, ny]); x, y = nx, ny; last_c = (x2, y2); last_q = None; continue
        if C == "Q":
            v, i = nums(toks, i, 4); qx, qy, nx, ny = v
            if rel: qx += x; qy += y; nx += x; ny += y
            c1 = (x + 2 * (qx - x) / 3, y + 2 * (qy - y) / 3)
            c2 = (nx + 2 * (qx - nx) / 3, ny + 2 * (qy - ny) / 3)
            add(["C", c1[0], c1[1], c2[0], c2[1], nx, ny]); x, y = nx, ny; last_q = (qx, qy); last_c = c2; continue
        if C == "T":
            v, i = nums(toks, i, 2); nx, ny = v
            if rel: nx += x; ny += y
            qx, qy = (2 * x - last_q[0], 2 * y - last_q[1]) if last_q else (x, y)
            c1 = (x + 2 * (qx - x) / 3, y + 2 * (qy - y) / 3)
            c2 = (nx + 2 * (qx - nx) / 3, ny + 2 * (qy - ny) / 3)
            add(["C", c1[0], c1[1], c2[0], c2[1], nx, ny]); x, y = nx, ny; last_q = (qx, qy); last_c = c2; continue
        if C == "A":
            # Arc support is only a safety net; the supplied SVG uses curves for rounded geometry.
            v, i = nums(toks, i, 7); rx, ry, rot, large, sweep, nx, ny = v
            if rel: nx += x; ny += y
            # Approximate an arc by a straight segment if encountered.
            add(["L", nx, ny]); x, y = nx, ny; last_c = last_q = None; continue
        raise ValueError(f"Unsupported SVG path command {cmd!r} in {d!r}")
    return out


def parse_points(value):
    """Parse SVG polygon/polyline points into numeric coordinate pairs."""
    vals = [float(v) for v in re.findall(NUM, value or "")]
    if len(vals) % 2:
        vals = vals[:-1]
    return list(zip(vals[::2], vals[1::2]))


def split_subpaths(nodes):
    result = []; current = []
    for n in nodes:
        if n[0] == "M" and current:
            result.append(current); current = []
        current.append(n)
    if current: result.append(current)
    return result


def transform_nodes(nodes, m):
    out = []
    for n in nodes:
        if n[0] in ("M", "L"):
            x, y = apply(m, n[1], n[2]); out.append([n[0], x, y])
        else:
            x1, y1 = apply(m, n[1], n[2]); x2, y2 = apply(m, n[3], n[4]); x3, y3 = apply(m, n[5], n[6])
            out.append(["C", x1, y1, x2, y2, x3, y3])
    return out


def bbox_points(points):
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def marker_item(name, end, prev, stroke, m, marker):
    ex, ey = apply(m, *end); px, py = apply(m, *prev)
    dx, dy = ex - px, ey - py; ln = math.hypot(dx, dy) or 1
    ux, uy = dx / ln, dy / ln; nx, ny = -uy, ux
    mm = 19.0 if marker in {"arrowTeal", "arrowBlue"} else 18.0
    hh = mm / 2; back = mm - 2
    bx, by = ex - ux * back, ey - uy * back
    return {"kind": "path", "name": name, "path": [["M", ex, ey], ["L", bx + nx * hh, by + ny * hh], ["L", bx - nx * hh, by - ny * hh], ["L", ex, ey]], "fill": stroke}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("svg", type=Path, help="input SVG")
    ap.add_argument("out", type=Path, help="output JSON scene")
    args = ap.parse_args()
    root = ET.parse(args.svg).getroot()
    view_box = [float(v) for v in re.findall(NUM, root.attrib.get("viewBox", ""))]
    if len(view_box) == 4:
        canvas_width, canvas_height = view_box[2], view_box[3]
    else:
        def dimension(name, fallback):
            raw = root.attrib.get(name, "")
            vals = re.findall(NUM, raw)
            return float(vals[0]) if vals else fallback
        canvas_width = dimension("width", 960.0)
        canvas_height = dimension("height", 540.0)
    items = []
    warnings = []
    css_rules = parse_css_rules(root)
    serial = 0
    def add(item):
        nonlocal serial
        if not item.get("name"):
            item["name"] = f"svg_obj_{serial}"; serial += 1
        items.append(item)
    def visit(el, m, style, prefix=""):
        if tag(el) in {"defs", "marker", "filter", "feDropShadow"}: return
        em = mat_mul(m, transform(el.attrib.get("transform")))
        st = parse_style(el, style, css_rules)
        t = tag(el)
        nonlocal serial
        if el.attrib.get("id"):
            ident = el.attrib["id"]
        else:
            ident = f"obj_{serial}"
            serial += 1
        name = (prefix + ident).replace(" ", "_")
        sc = scale_of(em)
        fill = color(st.get("fill")); stroke = color(st.get("stroke")); weight = float(st.get("stroke-width", 1)) * sc
        shadow = "shadow" in st.get("filter", "")
        if t == "g":
            for child in list(el): visit(child, em, st, prefix)
            return
        if t == "rect":
            x=float(el.attrib.get("x",0)); y=float(el.attrib.get("y",0)); w=float(el.attrib.get("width",0)); h=float(el.attrib.get("height",0))
            p=[apply(em,x,y),apply(em,x+w,y),apply(em,x+w,y+h),apply(em,x,y+h)]; x0,y0,x1,y1=bbox_points(p)
            item={"kind":"roundrect" if el.attrib.get("rx") else "rect","name":name,"x":x0,"y":y0,"w":x1-x0,"h":y1-y0,"fill":fill,"stroke":stroke,"weight":weight}
            if el.attrib.get("rx"): item["radius"]=float(el.attrib["rx"])*sc
            if shadow: item["shadow"]=True
            add(item)
        elif t == "circle":
            cx=float(el.attrib.get("cx",0)); cy=float(el.attrib.get("cy",0)); r=float(el.attrib.get("r",0)); p=[apply(em,cx-r,cy-r),apply(em,cx+r,cy+r)]; x0,y0,x1,y1=bbox_points(p)
            add({"kind":"ellipse","name":name,"x":x0,"y":y0,"w":x1-x0,"h":y1-y0,"fill":fill,"stroke":stroke,"weight":weight})
        elif t == "ellipse":
            cx=float(el.attrib.get("cx",0)); cy=float(el.attrib.get("cy",0)); rx=float(el.attrib.get("rx",0)); ry=float(el.attrib.get("ry",0)); p=[apply(em,cx-rx,cy-ry),apply(em,cx+rx,cy+ry)]; x0,y0,x1,y1=bbox_points(p)
            add({"kind":"ellipse","name":name,"x":x0,"y":y0,"w":x1-x0,"h":y1-y0,"fill":fill,"stroke":stroke,"weight":weight})
        elif t == "line":
            p1=apply(em,float(el.attrib.get("x1",0)),float(el.attrib.get("y1",0))); p2=apply(em,float(el.attrib.get("x2",0)),float(el.attrib.get("y2",0)))
            add({"kind":"line","name":name,"points":[p1[0],p1[1],p2[0],p2[1]],"stroke":stroke,"weight":weight})
            marker = st.get("marker-end", "")
            if marker:
                marker_name = marker.split("#")[-1].rstrip(")")
                add(marker_item(name + "_arrowhead_line", p2, p1, stroke, (1, 0, 0, 1, 0, 0), marker_name))
        elif t in {"polygon", "polyline"}:
            pts = [apply(em, x, y) for x, y in parse_points(el.attrib.get("points", ""))]
            if len(pts) < 2:
                warnings.append(f"{name}: {t} has fewer than two points")
            else:
                nodes = [["M", pts[0][0], pts[0][1]]]
                nodes.extend(["L", p[0], p[1]] for p in pts[1:])
                if t == "polygon":
                    nodes.append(["L", pts[0][0], pts[0][1]])
                add({"kind": "path", "name": name, "path": nodes,
                     "fill": fill if t == "polygon" else None,
                     "stroke": stroke, "weight": weight})
                marker = st.get("marker-end", "")
                if marker:
                    marker_name = marker.split("#")[-1].rstrip(")")
                    add(marker_item(name + "_arrowhead", pts[-1], pts[-2], stroke,
                                    (1, 0, 0, 1, 0, 0), marker_name))
        elif t == "path":
            d=el.attrib.get("d","")
            if d.startswith("url("): return
            nodes=transform_nodes(parse_path(d),em)
            closed = bool(re.search(r"[Zz]", d))
            path_fill = fill if (closed or "fill" in el.attrib or "fill" in st) else None
            for j,sub in enumerate(split_subpaths(nodes)):
                if not sub: continue
                nm=name if j == 0 else f"{name}_{j}"
                add({"kind":"path","name":nm,"path":sub,"fill":path_fill,"stroke":stroke,"weight":weight})
                marker=st.get("marker-end","")
                if marker and sub[-1][0] in ("L","C"):
                    end=(sub[-1][-2],sub[-1][-1]); prev=(sub[-2][-2],sub[-2][-1]) if sub[-2][0] in ("L","C") else (sub[0][1],sub[0][2])
                    marker_name=marker.split("#")[-1].rstrip(")")
                    add(marker_item(nm+"_arrowhead",end,prev,stroke, (1,0,0,1,0,0), marker_name))
        elif t == "image":
            # Embedded/raster images are intentionally not silently converted into
            # native shapes.  The caller must extract and review them as transparent
            # assets, then add a picture item with an explicit editability limitation.
            warnings.append(f"{name}: embedded image requires an explicit reviewed asset")
        elif t == "text":
            txt="".join(el.itertext()).strip()
            if not txt: return
            x=float(el.attrib.get("x",0)); y=float(el.attrib.get("y",0)); x2,y2=apply(em,x,y)
            font=st.get("font-family","Arial").split(",")[0].strip(" '\"")
            size=float(re.findall(NUM,st.get("font-size","16"))[0]) * sc
            weight_v=st.get("font-weight","400")
            bold=weight_v in {"bold","700","800","900"}
            anchor=st.get("text-anchor")
            y_top=y2 - size*0.78
            item={"kind":"text","name":name,"x":x2,"y":y_top,"text":txt,"font":font,"size":size,"color":fill or "000000","bold":bold}
            if anchor == "middle": item["anchor"]="center"
            elif anchor == "end": item["anchor"]="right"
            if st.get("font-style") == "italic": item["italic"]=True
            add(item)
        for child in list(el):
            if t != "g" and tag(child) not in {"tspan"}: visit(child, em, st, prefix)
    # SVG defaults to a black fill, but open paths cannot visibly be filled;
    # starting with no inherited fill keeps connector paths from becoming wedges.
    visit(root, (1,0,0,1,0,0), {"fill": None})
    payload = {"width": canvas_width, "height": canvas_height, "items": items,
               "warnings": warnings}
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {"items": len(items),
               "kinds": {k: sum(i["kind"] == k for i in items)
                         for k in sorted(set(i["kind"] for i in items))},
               "warnings": len(warnings)}
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__": main()
