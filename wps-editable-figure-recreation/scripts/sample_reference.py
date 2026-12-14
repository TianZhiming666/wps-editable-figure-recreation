"""Measure image size and sample a robust RGB color from a pixel or ROI."""

from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageStat


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--pixel", type=int, nargs=2, metavar=("X", "Y"))
    group.add_argument("--roi", type=int, nargs=4, metavar=("X1", "Y1", "X2", "Y2"))
    args = parser.parse_args()
    path = Path(args.image).expanduser().resolve()
    with Image.open(path) as source:
        image = source.convert("RGB")
    print(f"SIZE: {image.width}x{image.height}")
    if args.pixel:
        x, y = args.pixel
        if not (0 <= x < image.width and 0 <= y < image.height):
            parser.error("Pixel is outside the image")
        rgb = image.getpixel((x, y))
    elif args.roi:
        x1, y1, x2, y2 = args.roi
        if not (0 <= x1 < x2 <= image.width and 0 <= y1 < y2 <= image.height):
            parser.error("ROI must be a nonempty rectangle within the image")
        rgb = tuple(round(value) for value in ImageStat.Stat(image.crop((x1, y1, x2, y2))).median)
    else:
        return
    print("RGB: #{:02X}{:02X}{:02X}".format(*rgb))


if __name__ == "__main__":
    main()
