"""Create a source-vs-asset contact sheet before drawing in WPS."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from render_scene import preflight_scene


def checker(size: int, tile: int = 16) -> Image.Image:
    image = Image.new("RGB", (size, size), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    for y in range(0, size, tile):
        for x in range(0, size, tile):
            if (x // tile + y // tile) % 2:
                draw.rectangle((x, y, x + tile - 1, y + tile - 1), fill="#D9D9D9")
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    scene_path = Path(args.scene).expanduser().resolve()
    scene, _, _, _, assets = preflight_scene(scene_path)
    if not assets:
        print("No picture assets in scene; inspect native icon plans instead.")
        return
    destination = Path(args.output).expanduser().resolve()
    if destination.exists() and not args.overwrite:
        raise FileExistsError(destination)
    reference_path = Path(args.reference).expanduser().resolve()
    with Image.open(reference_path) as source:
        reference = source.convert("RGB")

    cell = 240
    heading = 42
    gap = 16
    row_height = cell + heading + gap
    sheet = Image.new("RGB", (cell * 3 + gap * 4, row_height * len(assets) + gap), "#F7F7F7")
    draw = ImageDraw.Draw(sheet)
    by_id = {item["id"]: item for item in scene["objects"] if item["type"] == "picture"}
    for row, asset in enumerate(assets):
        item = by_id[asset["id"]]
        crop = item.get("source_crop")
        if crop is None:
            crop = [item["x"], item["y"], item["x"] + item["w"], item["y"] + item["h"]]
        if len(crop) != 4:
            raise ValueError(f"source_crop for {item['id']!r} must be [x1,y1,x2,y2]")
        x1, y1, x2, y2 = map(int, crop)
        if not (0 <= x1 < x2 <= reference.width and 0 <= y1 < y2 <= reference.height):
            raise ValueError(f"source_crop for {item['id']!r} is outside the reference")
        original = reference.crop((x1, y1, x2, y2))
        with Image.open(asset["filepath"]) as image:
            prepared = image.convert("RGBA")
        y = row * row_height + gap
        for col, label in enumerate(("Reference crop", "Prepared on white", "Prepared on checker")):
            x = gap + col * (cell + gap)
            draw.text((x, y), f"{item['id']} | {label}", fill="#111111")
            area = (x, y + heading, x + cell, y + heading + cell)
            if col == 2:
                sheet.paste(checker(cell), area[:2])
            else:
                draw.rectangle(area, fill="#FFFFFF")
            picture = original.convert("RGBA") if col == 0 else prepared
            thumbnail = ImageOps.contain(picture, (cell - 16, cell - 16), Image.Resampling.LANCZOS)
            px = x + (cell - thumbnail.width) // 2
            py = y + heading + (cell - thumbnail.height) // 2
            sheet.paste(thumbnail, (px, py), thumbnail)
    destination.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(destination)
    print(json.dumps({"review_sheet": str(destination), "picture_assets": len(assets)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
