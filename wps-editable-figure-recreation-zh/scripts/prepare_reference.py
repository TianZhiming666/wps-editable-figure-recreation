#!/usr/bin/env python3
"""Copy a supplied reference into a task directory and rasterize SVG/PDF inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import uuid
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest().upper()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    args = ap.parse_args()
    source = args.input.expanduser().resolve()
    if not source.is_file():
        raise SystemExit(f"missing reference: {source}")
    out = args.output_dir.expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    current_hash = sha256(source)
    prior_manifest = out / "source-manifest.json"
    stale_outputs = any((out / name).exists() for name in ("figure.pptx", "preview.png", "audit-final.md", "audit-evidence.json"))
    if prior_manifest.exists():
        previous = json.loads(prior_manifest.read_text(encoding="utf-8-sig"))
        if previous.get("source_sha256", "").upper() != current_hash:
            raise SystemExit("Refusing to change the reference in an existing task directory; use a fresh empty directory.")
        previous_raster = Path(previous.get("reference_png", str(out / "reference.png")))
        if previous_raster.exists():
            print(json.dumps(previous, ensure_ascii=False))
            return 0
    elif stale_outputs:
        raise SystemExit("Existing delivery files have no source manifest; use a fresh empty directory.")
    copied = out / f"reference{source.suffix.lower()}"
    if copied.resolve() != source:
        shutil.copy2(source, copied)
    suffix = source.suffix.lower()
    raster = out / "reference.png"
    if suffix == ".svg":
        try:
            import cairosvg  # type: ignore
        except ImportError as exc:
            raise SystemExit("SVG input requires cairosvg; install it in the same Python environment") from exc
        cairosvg.svg2png(url=str(source), write_to=str(raster))
    elif suffix in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}:
        from PIL import Image

        with Image.open(source) as im:
            im.convert("RGBA").save(raster)
    else:
        raise SystemExit(f"unsupported reference format {suffix}; convert it to PNG or SVG first")
    from PIL import Image

    with Image.open(raster) as im:
        width, height = im.size
    manifest = {
        "task_id": str(uuid.uuid4()),
        "source": str(source),
        "source_sha256": current_hash,
        "source_suffix": suffix,
        "reference_png": str(raster),
        "reference_png_sha256": sha256(raster),
        "width_px": width,
        "height_px": height,
        "whole_reference_picture_forbidden": True,
    }
    (out / "source-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
