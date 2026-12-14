#!/usr/bin/env python3
"""Create a measurement candidate map for a raster scientific figure.

This is a measurement aid, not an automatic vectorizer. It records the source
canvas, background estimate, dominant role colors, connected foreground regions,
and strong horizontal/vertical runs. Text, arrows, dashed lines, and occlusion
still require visual confirmation before entering a WPS scene.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image


def connected_components(mask: np.ndarray, min_area: int) -> list[dict]:
    try:
        from scipy import ndimage  # type: ignore

        labels, count = ndimage.label(mask, structure=np.ones((3, 3), dtype=np.uint8))
        objects = ndimage.find_objects(labels)
        out = []
        for idx, slc in enumerate(objects, start=1):
            if slc is None:
                continue
            area = int((labels[slc] == idx).sum())
            if area < min_area:
                continue
            y0, y1 = slc[0].start, slc[0].stop
            x0, x1 = slc[1].start, slc[1].stop
            out.append({"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0, "area": area})
        return sorted(out, key=lambda x: x["area"], reverse=True)
    except Exception:
        # Small dependency-free fallback for environments without scipy.
        h, w = mask.shape
        seen = np.zeros_like(mask, dtype=bool)
        out = []
        for sy, sx in zip(*np.nonzero(mask)):
            if seen[sy, sx]:
                continue
            stack = [(int(sy), int(sx))]
            seen[sy, sx] = True
            area = 0; x0 = x1 = int(sx); y0 = y1 = int(sy)
            while stack:
                y, x = stack.pop(); area += 1
                x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y)
                for yy in range(max(0, y - 1), min(h, y + 2)):
                    for xx in range(max(0, x - 1), min(w, x + 2)):
                        if mask[yy, xx] and not seen[yy, xx]:
                            seen[yy, xx] = True; stack.append((yy, xx))
            if area >= min_area:
                out.append({"x": x0, "y": y0, "w": x1 - x0 + 1, "h": y1 - y0 + 1, "area": area})
        return sorted(out, key=lambda x: x["area"], reverse=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--min-area", type=int, default=20)
    args = ap.parse_args()

    im = Image.open(args.image).convert("RGBA")
    arr = np.asarray(im)
    rgb = arr[..., :3].astype(np.float32)
    # Compare composited visible color, excluding transparent canvas pixels.
    a = arr[..., 3:4].astype(np.float32) / 255
    rgb = rgb * a + 255 * (1-a)
    alpha = arr[..., 3]
    h, w = rgb.shape[:2]
    patch = np.concatenate([
        rgb[: min(12, h), : min(12, w)].reshape(-1, 3),
        rgb[: min(12, h), max(0, w - 12):].reshape(-1, 3),
        rgb[max(0, h - 12):, : min(12, w)].reshape(-1, 3),
        rgb[max(0, h - 12):, max(0, w - 12):].reshape(-1, 3),
    ])
    bg = np.median(patch, axis=0).astype(int)
    distance = np.sqrt(((rgb - bg) ** 2).sum(axis=2))
    mask = (distance > 18) & (alpha > 0)

    quantized = (rgb // 16) * 16
    colors = Counter(map(tuple, quantized[mask].astype(np.uint8).reshape(-1, 3)))
    exact = Counter(map(tuple, rgb[mask].astype(np.uint8).reshape(-1, 3)))
    dominant = [
        {"rgb_approx": [int(v) for v in c], "pixels": int(n)}
        for c, n in colors.most_common(20)
    ]
    comps = connected_components(mask, args.min_area)[:200]
    row_strength = mask.sum(axis=1)
    col_strength = mask.sum(axis=0)
    rows = [int(i) for i in np.where(row_strength >= max(8, int(w * 0.25)))[0]]
    cols = [int(i) for i in np.where(col_strength >= max(8, int(h * 0.25)))[0]]
    payload = {
        "source": str(args.image.resolve()),
        "width_px": w,
        "height_px": h,
        "background_rgb_estimate": bg.tolist(),
        "dominant_quantized_colors": dominant,
        "dominant_exact_color_candidates": [{"rgb": [int(v) for v in c], "pixels": int(n)} for c,n in exact.most_common(30)],
        "color_sampling_warning": "Quantized colors are only group candidates. Use exact unobstructed ROI samples for drawing.",
        "foreground_components": comps,
        "strong_rows": rows,
        "strong_columns": cols,
        "limitations": [
            "Components are candidates only; text, arrows, dashed lines and occlusion require visual confirmation.",
            "Do not use this output to paste the whole raster as a slide background.",
        ],
    }
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"width_px": w, "height_px": h, "components": len(comps), "dominant_colors": len(dominant)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
