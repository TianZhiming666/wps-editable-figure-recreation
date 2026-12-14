"""Check a local WPS Slide MCP through its real stdio protocol.

Run with the Python environment that contains the MCP package. The optional
--draw probe creates a separate disposable presentation, not a user document.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def parse_tool_result(result):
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


async def probe(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    command = sys.executable
    server_args = ["-m", "wps_slide_mcp.server"]
    if args.source_root:
        source = Path(args.source_root).expanduser().resolve() / "src"
        if not (source / "wps_slide_mcp" / "server.py").is_file():
            raise FileNotFoundError(f"WPS slide server not found in {source}")
        env["PYTHONPATH"] = str(source) + os.pathsep + env.get("PYTHONPATH", "")
    else:
        # A configured MCP may live only on its own PYTHONPATH/venv. A plain
        # import in this probe's interpreter does not establish that it is missing.
        config_root = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
        config_file = config_root / "config.toml"
        if config_file.is_file():
            try:
                try:
                    import tomllib
                except ImportError:
                    import tomli as tomllib
                registered = tomllib.loads(config_file.read_text(encoding="utf-8-sig")).get("mcp_servers", {}).get("wps_slide_mcp", {})
                if registered.get("command") and isinstance(registered.get("args", []), list):
                    command = registered["command"]
                    server_args = registered.get("args", [])
                    env.update({str(k): str(v) for k, v in registered.get("env", {}).items()})
                    print("USING_REGISTERED_SERVER: command/args/env from current CODEX_HOME config")
            except (ImportError, ValueError, OSError) as exc:
                raise RuntimeError("Cannot read the registered MCP config; pass --source-root explicitly instead of assuming the module is absent") from exc

    params = StdioServerParameters(
        command=command,
        args=server_args,
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            names = {tool.name for tool in (await session.list_tools()).tools}
            required = {"app", "pres", "slide", "shape_add", "export"}
            missing = required - names
            if missing:
                raise RuntimeError(f"Missing base tools: {', '.join(sorted(missing))}")

            print("CONNECTED: WPS Slide MCP")
            print("TOOLS:", ", ".join(sorted(names)))
            info = parse_tool_result(await session.call_tool("app", arguments={"action": "info"}))
            print("APP:", json.dumps(info, ensure_ascii=False))
            if not args.draw:
                return

            output = Path(args.output_dir).expanduser().resolve() if args.output_dir else Path(
                tempfile.mkdtemp(prefix="wps-mcp-probe-")
            )
            output.mkdir(parents=True, exist_ok=True)
            deck = output / "wps-mcp-probe.pptx"
            preview = output / "wps-mcp-probe.png"

            async def call(name, arguments):
                return parse_tool_result(await session.call_tool(name, arguments=arguments))

            created = await call("pres", {"action": "create"})
            presentation_name = created["presentation_name"]
            await call("pres", {"action": "activate", "name": presentation_name})
            try:
                added = await call("slide", {"action": "add", "layout_index": 12})
            except RuntimeError:
                added = await call("slide", {"action": "add", "layout_index": 1})
            index = added["slide_index"]
            shape = await call("shape_add", {
                "action": "rectangle", "left": 40, "top": 40,
                "width": 100, "height": 60, "slide_index": index,
            })
            print("SHAPE:", shape.get("shape_name", "created"))
            await call("pres", {"action": "activate", "name": presentation_name})
            await call("pres", {"action": "save", "filepath": str(deck)})
            await call("export", {
                "action": "slide_image", "filepath": str(preview),
                "slide_index": index, "img_width": 640, "img_height": 360,
            })
            if not deck.is_file() or deck.stat().st_size == 0:
                raise RuntimeError(f"PPTX not saved: {deck}")
            if not preview.is_file() or preview.stat().st_size == 0:
                raise RuntimeError(f"Slide image not exported: {preview}")
            print("PPTX:", deck)
            print("PREVIEW:", preview)
            await call("pres", {"action": "activate", "name": deck.name})
            active = await call("app", {"action": "info"})
            if active.get("active_presentation") != deck.name:
                raise RuntimeError("The probe presentation is not active; refusing to close another document")
            await call("pres", {"action": "close", "save": False})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", help="Local office-mcp checkout, if not installed into this Python")
    parser.add_argument("--draw", action="store_true", help="Create, save and export a disposable WPS slide")
    parser.add_argument("--output-dir", help="Directory for the optional disposable slide and preview")
    args = parser.parse_args()
    try:
        asyncio.run(probe(args))
    except Exception as exc:
        print(f"PROBE FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
