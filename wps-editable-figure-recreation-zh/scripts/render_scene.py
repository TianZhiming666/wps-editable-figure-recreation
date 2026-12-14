"""Render a measured JSON scene with the public WPS Slide MCP base tools.

First-creation helper only. A task locks one target; use apply_edits in place
for revisions. --overwrite never authorizes creating a second target deck.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import zipfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def parse_result(result):
    message = "\n".join(block.text for block in result.content if block.type == "text")
    if result.isError:
        raise RuntimeError(message or "MCP tool returned an error")
    try:
        payload = json.loads(message)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"MCP returned non-JSON text: {message[:300]}") from exc
    if isinstance(payload, dict) and "error" in payload:
        raise RuntimeError(f"{payload['error']} (tool: {payload.get('tool', 'unknown')})")
    return payload


def api_color(value: str, swap_rb: bool) -> str:
    rgb = value.lstrip("#").upper()
    if len(rgb) != 6 or any(c not in "0123456789ABCDEF" for c in rgb):
        raise ValueError(f"Expected six-digit RGB color, got {value!r}")
    return rgb[4:6] + rgb[2:4] + rgb[0:2] if swap_rb else rgb


def scaled(value, factor):
    return round(float(value) * factor, 3)


def lock_task_target(scene_path: Path, output: Path):
    """Keep retries from creating another revision/window for the same scene."""
    task_dir = scene_path.expanduser().resolve().parent
    registry = task_dir / ".wps-target.json"
    if registry.exists():
        record = json.loads(registry.read_text(encoding="utf-8"))
        target = Path(record["target_pptx"]).resolve()
        if target != output:
            raise ValueError(f"This task already owns {target}. Do not create a second deck; edit that target in place.")
        if record.get("presentation_name") or target.exists():
            raise ValueError(f"Target already created: {target}. Use apply_edits.py --input <target> --in-place, not the new-deck renderer.")
        return registry, record
    if output.exists():
        raise FileExistsError(f"Target exists: {output}. Use an in-place edit; --overwrite is not permission to rebuild it.")
    record = {"schema_version": 1, "target_pptx": str(output), "scene": str(scene_path.resolve()), "status": "RESERVED"}
    with registry.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)
    return registry, record


def find_open_presentation(presentations, source: Path):
    """Match a saved target by full path, never by a possibly ambiguous title."""
    target = source.resolve()
    for item in presentations:
        fullname = item.get("fullname")
        if not fullname:
            continue
        try:
            candidate = Path(fullname).resolve()
            if candidate.samefile(target):
                return item["name"]
        except OSError:
            if os.path.normcase(os.path.abspath(fullname)) == os.path.normcase(str(target)):
                return item["name"]
    return None


def required_number(item, key):
    if key not in item:
        raise ValueError(f"Object {item.get('id', '?')!r} needs {key}")
    return float(item[key])


def preflight_scene(scene_path: Path):
    """Validate the complete scene and picture assets before opening WPS."""
    scene_path = scene_path.expanduser().resolve()
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    canvas = scene["canvas"]
    width_px = int(canvas["width_px"])
    height_px = int(canvas["height_px"])
    slide_width_pt = float(canvas.get("slide_width_pt", 960))
    if min(width_px, height_px, slide_width_pt) <= 0:
        raise ValueError("Canvas dimensions must be positive")
    objects = scene["objects"]
    if not objects:
        raise ValueError("Scene has no objects")
    ids = [item["id"] for item in objects]
    if len(ids) != len(set(ids)):
        raise ValueError("Every object id must be unique")

    assets = []
    for item in objects:
        kind = item["type"]
        if kind not in {"rect", "oval", "text", "line", "arrow", "picture"}:
            raise ValueError(f"Unsupported object type {kind!r} for {item['id']!r}")
        if kind == "line":
            for key in ("x1", "y1", "x2", "y2"):
                required_number(item, key)
        else:
            for key in ("x", "y", "w", "h"):
                required_number(item, key)
            if min(float(item["w"]), float(item["h"])) <= 0:
                raise ValueError(f"Object {item['id']!r} has a nonpositive size")
        if kind == "text" and "text" not in item:
            raise ValueError(f"Text object {item['id']!r} needs text")
        for key in ("fill", "stroke", "font_color"):
            if key in item:
                api_color(item[key], False)
        if kind != "picture":
            continue

        raw_path = Path(item["filepath"]).expanduser()
        picture = (scene_path.parent / raw_path).resolve() if not raw_path.is_absolute() else raw_path.resolve()
        if not picture.is_file():
            raise FileNotFoundError(f"Picture asset for {item['id']!r} is missing: {picture}")
        from PIL import Image

        with Image.open(picture) as image:
            source_size = image.size
            alpha = image.getchannel("A") if "A" in image.getbands() else None
            alpha_extrema = alpha.getextrema() if alpha is not None else None
        if item.get("requires_alpha") and (alpha_extrema is None or alpha_extrema[0] == 255 or alpha_extrema[1] == 0):
            raise ValueError(f"Picture asset {item['id']!r} needs real transparency: {picture}")
        scale = min(source_size[0] / float(item["w"]), source_size[1] / float(item["h"]))
        required_scale = float(item.get("min_source_scale", 1.0))
        if required_scale <= 0:
            raise ValueError(f"Picture asset {item['id']!r} has a nonpositive min_source_scale")
        if scale < required_scale:
            raise ValueError(
                f"Picture asset {item['id']!r} is too small ({source_size[0]}x{source_size[1]}); "
                f"need at least {required_scale:g}x the displayed size"
            )
        assets.append({
            "id": item["id"], "filepath": str(picture),
            "source_px": list(source_size), "display_px": [item["w"], item["h"]],
            "source_scale": round(scale, 2), "has_transparency": bool(alpha_extrema and alpha_extrema[0] < 255),
        })
    return scene, width_px, height_px, slide_width_pt, assets


async def render(args):
    scene, width_px, height_px, slide_width_pt, assets = preflight_scene(Path(args.scene))
    factor = slide_width_pt / width_px
    objects = scene["objects"]
    print(json.dumps({"preflight": "OK", "objects": len(objects), "picture_assets": assets}, ensure_ascii=False))
    if args.preflight_only:
        return

    output = Path(args.output).expanduser().resolve()
    preview = Path(args.preview).expanduser().resolve()
    mapping = output.with_suffix(".objects.json")
    for path in (output, preview, mapping):
        if path.exists() and not args.overwrite:
            raise FileExistsError(f"Existing output: {path}; keep the existing target and edit it in place.")
        path.parent.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if args.source_root:
        source = Path(args.source_root).expanduser().resolve() / "src"
        if not (source / "wps_slide_mcp" / "server.py").is_file():
            raise FileNotFoundError(f"WPS MCP source not found in {source}")
        env["PYTHONPATH"] = str(source) + os.pathsep + env.get("PYTHONPATH", "")

    params = StdioServerParameters(command=sys.executable, args=["-m", "wps_slide_mcp.server"], env=env)
    registry, target_record = lock_task_target(Path(args.scene), output)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = {tool.name for tool in (await session.list_tools()).tools}
            required = {"app", "pres", "slide", "shape_add", "shape_format", "font", "export"}
            if missing := required - tools:
                raise RuntimeError(f"Missing public base tools: {', '.join(sorted(missing))}")

            async def call(name, arguments):
                return parse_result(await session.call_tool(name, arguments=arguments))

            existing = await call("pres", {"action": "list"})
            if find_open_presentation(existing["presentations"], output):
                raise ValueError("The target is already open. Reuse it through in-place MCP edits.")
            created = await call("pres", {"action": "create"})
            document_name = created["presentation_name"]
            target_record.update({"presentation_name": document_name, "status": "CREATED"})
            registry.write_text(json.dumps(target_record, ensure_ascii=False, indent=2), encoding="utf-8")
            await call("pres", {"action": "activate", "name": document_name})
            await call("pres", {
                "action": "set_slide_size", "width": slide_width_pt,
                "height": slide_width_pt * height_px / width_px,
            })
            try:
                added = await call("slide", {"action": "add", "layout_index": 12})
            except RuntimeError:
                # Some unmodified WPS MCP builds reject the blank layout.
                added = await call("slide", {"action": "add", "layout_index": 1})
            slide_index = added["slide_index"]
            # A nonblank fallback layout can insert empty title/subtitle placeholders.
            # The slide was just created, so every shape at this point is layout residue.
            if "shape_organize" in tools:
                initial = await call("shape_organize", {"action": "list", "slide_index": slide_index})
                for placeholder in reversed(initial["shapes"]):
                    await call("shape_organize", {
                        "action": "delete", "name_or_index": placeholder["name"],
                        "slide_index": slide_index,
                    })
            await call("app", {"action": "show"})
            name_map = {}

            for item in objects:
                await call("pres", {"action": "activate", "name": document_name})
                kind = item["type"]
                common = {"slide_index": slide_index}
                if kind in {"rect", "oval", "text", "arrow", "picture"}:
                    common.update({
                        "left": scaled(required_number(item, "x"), factor),
                        "top": scaled(required_number(item, "y"), factor),
                        "width": scaled(required_number(item, "w"), factor),
                        "height": scaled(required_number(item, "h"), factor),
                    })
                if kind == "rect":
                    request = {"action": "rectangle", **common}
                elif kind == "oval":
                    request = {"action": "oval", **common}
                elif kind == "text":
                    request = {"action": "text_box", "text": str(item["text"]), **common}
                elif kind == "arrow":
                    request = {"action": "arrow", **common}
                elif kind == "picture":
                    raw_path = Path(item["filepath"]).expanduser()
                    picture = (Path(args.scene).expanduser().resolve().parent / raw_path).resolve() if not raw_path.is_absolute() else raw_path.resolve()
                    request = {"action": "picture", "filepath": str(picture), **common}
                elif kind == "line":
                    request = {
                        "action": "line", "slide_index": slide_index,
                        "begin_x": scaled(required_number(item, "x1"), factor),
                        "begin_y": scaled(required_number(item, "y1"), factor),
                        "end_x": scaled(required_number(item, "x2"), factor),
                        "end_y": scaled(required_number(item, "y2"), factor),
                    }
                else:
                    raise ValueError(f"Unsupported object type {kind!r} for {item['id']!r}")

                shape = await call("shape_add", request)
                shape_name = shape["shape_name"]
                name_map[item["id"]] = shape_name
                if kind != "picture" and "fill" in item:
                    await call("shape_format", {
                        "action": "set_fill", "name_or_index": shape_name,
                        "color_rgb": api_color(item["fill"], args.swap_rb),
                        "slide_index": slide_index,
                    })
                if kind != "picture" and "stroke" in item:
                    await call("shape_format", {
                        "action": "set_line", "name_or_index": shape_name,
                        "color_rgb": api_color(item["stroke"], args.swap_rb),
                        "weight": scaled(item.get("stroke_width_px", 1), factor),
                        "slide_index": slide_index,
                    })
                if kind == "text":
                    font = {"name_or_index": shape_name, "slide_index": slide_index}
                    for source, target in (("font_name", "font_name"), ("bold", "bold"),
                                           ("alignment", "alignment")):
                        if source in item:
                            font[target] = item[source]
                    if "font_size_px" in item:
                        font["font_size"] = scaled(item["font_size_px"], factor)
                    if "font_color" in item:
                        font["font_color"] = api_color(item["font_color"], args.swap_rb)
                    await call("font", font)
                print(f"DRAWN {item['id']}: {shape_name}", flush=True)

            await call("pres", {"action": "activate", "name": document_name})
            await call("pres", {"action": "save", "filepath": str(output)})
            await call("export", {
                "action": "slide_image", "filepath": str(preview),
                "slide_index": slide_index, "img_width": width_px, "img_height": height_px,
            })
            if not output.is_file() or not preview.is_file():
                raise RuntimeError("WPS did not create the PPTX and preview")
            mapping.write_text(json.dumps(name_map, ensure_ascii=False, indent=2), encoding="utf-8")
            target_record["status"] = "SAVED"
            registry.write_text(json.dumps(target_record, ensure_ascii=False, indent=2), encoding="utf-8")
            with zipfile.ZipFile(output) as archive:
                media_count = len([n for n in archive.namelist() if n.startswith("ppt/media/")])
            print(json.dumps({
                "pptx": str(output), "preview": str(preview),
                "object_map": str(mapping),
                "native_objects": sum(item["type"] != "picture" for item in objects),
                "media_files": media_count,
            }, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True, help="Measured scene JSON")
    parser.add_argument("--output", help="New PPTX path; required unless --preflight-only")
    parser.add_argument("--preview", help="WPS-exported PNG path; required unless --preflight-only")
    parser.add_argument("--preflight-only", action="store_true", help="Validate all scene objects and picture assets without opening WPS")
    parser.add_argument("--standalone-session", action="store_true", help="Start a separate MCP service only when no other WPS MCP write connection is active")
    parser.add_argument("--source-root", help="Local office-mcp checkout if not installed in this Python")
    parser.add_argument("--swap-rb", action="store_true", help="Reverse red/blue inputs for a server with RGB/BGR mismatch")
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing this script's output files")
    args = parser.parse_args()
    if not args.preflight_only and not args.standalone_session:
        parser.error("--standalone-session is required to start MCP; use the existing live MCP tools when connected")
    if not args.preflight_only and (not args.output or not args.preview):
        parser.error("--output and --preview are required unless --preflight-only is used")
    try:
        asyncio.run(render(args))
    except Exception as exc:
        print(f"RENDER FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
