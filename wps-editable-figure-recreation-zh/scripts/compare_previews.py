"""Create same-size overlay and difference images for visual audit.

Requires Pillow. The numeric difference is a navigation aid, not an
acceptance score: antialiasing and font rendering can move many pixels.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageStat


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--preview", required=True)
    parser.add_argument("--overlay", required=True)
    parser.add_argument("--diff", required=True)
    args = parser.parse_args()

    reference = Image.open(args.reference).convert("RGB")
    preview = Image.open(args.preview).convert("RGB")
    if preview.size != reference.size:
        preview = preview.resize(reference.size, Image.Resampling.LANCZOS)

    overlay = Image.blend(reference, preview, 0.5)
    raw_diff = ImageChops.difference(reference, preview)
    visible_diff = ImageEnhance.Contrast(raw_diff).enhance(3)

    overlay_path = Path(args.overlay).expanduser().resolve()
    diff_path = Path(args.diff).expanduser().resolve()
    overlay_path.parent.mkdir(parents=True, exist_ok=True)
    diff_path.parent.mkdir(parents=True, exist_ok=True)
    overlay.save(overlay_path)
    visible_diff.save(diff_path)

    mean = ImageStat.Stat(raw_diff).mean
    print("SIZE:", reference.size)
    print("MEAN_ABS_RGB:", ",".join(f"{value:.2f}" for value in mean))
    print("OVERLAY:", overlay_path)
    print("DIFF:", diff_path)


if __name__ == "__main__":
    main()
