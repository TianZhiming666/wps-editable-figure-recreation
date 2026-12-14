"""Apply a measured batch of edits to an existing PPTX through WPS Slide MCP.

Use --object-map for decks created by render_scene.py, or shape_name in each
edit for an arbitrary existing deck. Default is a backed-up in-place edit.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from render_scene import api_color, find_open_presentation, parse_result, scaled


async def apply(args):
    source = Path(args.input).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    preview = Path(args.preview).expanduser().resolve()
    output = source if args.in_place else Path(args.output).expanduser().resolve()
    if output == source and not args.in_place:
        raise ValueError("Use --in-place to edit the input file directly")
    if output.exists() and output != source and not args.overwrite:
        raise FileExistsError(f"Existing output: {output}; choose a new path or pass --overwrite")
    if preview.exists() and not args.overwrite:
        raise FileExistsError(f"Existing preview: {preview}; choose a new path or pass --overwrite")
    output.parent.mkdir(parents=True, exist_ok=True)
    preview.parent.mkdir(parents=True, exist_ok=True)

    edit_doc = json.loads(Path(args.edits).read_text(encoding="utf-8"))
    canvas = edit_doc["canvas"]
    width_px, height_px = int(canvas["width_px"]), int(canvas["height_px"])
    factor = float(canvas.get("slide_width_pt", 960)) / width_px
    if min(width_px, height_px, factor) <= 0:
        raise ValueError("Canvas dimensions must be positive")
    edits = edit_doc["edits"]
    if not edits:
        raise ValueError("The edits list is empty")
    name_map = json.loads(Path(args.object_map).read_text(encoding="utf-8")) if args.object_map else {}

    if args.in_place:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = source.with_name(source.stem + ".before-edit-" + stamp + source.suffix)
        if backup.exists():
            raise FileExistsError(backup)
        shutil.copy2(source, backup)
        print("BACKUP:", backup)

    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if args.source_root:
        module_src = Path(args.source_root).expanduser().resolve() / "src"
        if not (module_src / "wps_slide_mcp" / "server.py").is_file():
            raise FileNotFoundError(f"WPS MCP source not found in {module_src}")
        env["PYTHONPATH"] = str(module_src) + os.pathsep + env.get("PYTHONPATH", "")

    params = StdioServerParameters(command=sys.executable, args=["-m", "wps_slide_mcp.server"], env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            names = {tool.name for tool in (await session.list_tools()).tools}
            required = {"pres", "shape_format", "shape_organize", "text", "font", "export"}
            if missing := required - names:
                raise RuntimeError(f"Missing base tools: {', '.join(sorted(missing))}")

            async def call(name, arguments):
                return parse_result(await session.call_tool(name, arguments=arguments))

            current = await call("pres", {"action": "list"})
            document_name = find_open_presentation(current["presentations"], source)
            if document_name:
                print("REUSED:", document_name)
            else:
                opened = await call("pres", {"action": "open", "filepath": str(source)})
                document_name = opened["presentation_name"]
                print("OPENED:", document_name)
            for item in edits:
                shape_name = item.get("shape_name") or name_map.get(item.get("id"))
                if not shape_name:
                    raise ValueError(f"No shape_name or mapped id for edit {item!r}")
                index = int(item.get("slide_index", args.slide_index))
                await call("pres", {"action": "activate", "name": document_name})
                if item.get("delete"):
                    await call("shape_organize", {
                        "action": "delete", "name_or_index": shape_name, "slide_index": index,
                    })
                    print("DELETED:", shape_name)
                    continue

                position = {
                    target: scaled(item[source_key], factor)
                    for source_key, target in (("x", "left"), ("y", "top"),
                                               ("w", "width"), ("h", "height"))
                    if source_key in item
                }
                if position:
                    await call("shape_format", {
                        "action": "set_position", "name_or_index": shape_name,
                        "slide_index": index, **position,
                    })
                if "fill" in item:
                    await call("shape_format", {
                        "action": "set_fill", "name_or_index": shape_name,
                        "slide_index": index,
                        "color_rgb": api_color(item["fill"], args.swap_rb),
                    })
                if "stroke" in item:
                    await call("shape_format", {
                        "action": "set_line", "name_or_index": shape_name,
                        "slide_index": index,
                        "color_rgb": api_color(item["stroke"], args.swap_rb),
                        "weight": scaled(item.get("stroke_width_px", 1), factor),
                    })
                if "text" in item:
                    await call("text", {
                        "action": "set", "name_or_index": shape_name,
                        "text": str(item["text"]), "slide_index": index,
                    })
                font = {"name_or_index": shape_name, "slide_index": index}
                for key in ("font_name", "bold", "alignment"):
                    if key in item:
                        font[key] = item[key]
                if "font_size_px" in item:
                    font["font_size"] = scaled(item["font_size_px"], factor)
                if "font_color" in item:
                    font["font_color"] = api_color(item["font_color"], args.swap_rb)
                if len(font) > 2:
                    await call("font", font)
                print("EDITED:", shape_name)

            await call("pres", {"action": "activate", "name": document_name})
            save_args = {"action": "save"}
            if not args.in_place:
                save_args["filepath"] = str(output)
            await call("pres", save_args)
            await call("export", {
                "action": "slide_image", "filepath": str(preview),
                "slide_index": args.slide_index,
                "img_width": width_px, "img_height": height_px,
            })
            if not output.is_file() or not preview.is_file():
                raise RuntimeError("WPS did not save the revision and preview")
            print("PPTX:", output)
            print("PREVIEW:", preview)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Existing PPTX")
    parser.add_argument("--edits", required=True, help="Batch edit JSON")
    parser.add_argument("--output", help="Separate copy only when the user explicitly requests it; default edits input in place")
    parser.add_argument("--preview", required=True)
    parser.add_argument("--object-map", help="ID-to-shape-name JSON from render_scene.py")
    parser.add_argument("--slide-index", type=int, default=1)
    parser.add_argument("--source-root", help="Local office-mcp checkout if not installed in this Python")
    parser.add_argument("--swap-rb", action="store_true")
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing output and preview files")
    parser.add_argument("--in-place", action="store_true", help="Back up input, then edit it in place")
    parser.add_argument("--standalone-session", action="store_true", help="Start a separate MCP service only when no other WPS MCP write connection is active")
    args = parser.parse_args()
    if not args.standalone_session:
        parser.error("--standalone-session is required to start MCP; use the existing live MCP tools when connected")
    if args.in_place and args.output:
        parser.error("Choose --in-place or an explicitly requested --output copy, not both")
    if not args.output:
        args.in_place = True
    try:
        asyncio.run(apply(args))
    except Exception as exc:
        print(f"EDIT FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
