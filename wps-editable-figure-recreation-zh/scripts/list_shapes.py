"""List native shapes and slide dimensions in an existing WPS presentation."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from render_scene import find_open_presentation, parse_result


async def inspect(args):
    source = Path(args.input).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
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

            async def call(name, arguments):
                return parse_result(await session.call_tool(name, arguments=arguments))

            current = await call("pres", {"action": "list"})
            name = find_open_presentation(current["presentations"], source)
            if name:
                print("REUSED:", name)
            else:
                opened = await call("pres", {"action": "open", "filepath": str(source)})
                name = opened["presentation_name"]
                print("OPENED:", name)
            await call("pres", {"action": "activate", "name": name})
            properties = await call("pres", {"action": "get_properties"})
            count = int(properties["slides_count"])
            if args.slide_index and not 1 <= args.slide_index <= count:
                raise ValueError(f"Slide index {args.slide_index} out of range 1..{count}")
            indexes = [args.slide_index] if args.slide_index else range(1, count + 1)
            slides = []
            for index in indexes:
                result = await call("shape_organize", {"action": "list", "slide_index": index})
                shapes = result["shapes"]
                if args.include_text:
                    for shape in shapes:
                        if shape.get("has_text"):
                            try:
                                shape["text"] = (await call("text", {
                                    "action": "get", "name_or_index": shape["name"], "slide_index": index,
                                }))["text"]
                            except Exception as exc:
                                shape["text_error"] = str(exc)
                slides.append({"index": index, "shapes": shapes})
            report = {"presentation": str(source), "properties": properties, "slides": slides}
            serialized = json.dumps(report, ensure_ascii=False, indent=2)
            if args.output:
                destination = Path(args.output).expanduser().resolve()
                if destination.exists() and not args.overwrite:
                    raise FileExistsError(destination)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(serialized, encoding="utf-8")
                print("REPORT:", destination)
            else:
                print(serialized)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Existing PPTX path")
    parser.add_argument("--slide-index", type=int, help="One-based slide index; omit for all slides")
    parser.add_argument("--include-text", action="store_true", help="Read text from text-bearing shapes")
    parser.add_argument("--output", help="Write JSON report to this path")
    parser.add_argument("--source-root", help="Local office-mcp checkout if not installed in this Python")
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing an existing report")
    parser.add_argument("--standalone-session", action="store_true", help="Start a separate MCP service only when no other WPS MCP write connection is active")
    args = parser.parse_args()
    if not args.standalone_session:
        parser.error("--standalone-session is required to start MCP; use the existing live MCP tools when connected")
    try:
        asyncio.run(inspect(args))
    except Exception as exc:
        print(f"INSPECT FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
