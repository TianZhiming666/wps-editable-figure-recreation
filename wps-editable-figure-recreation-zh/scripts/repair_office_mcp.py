"""Diagnose one known Python syntax/data typo in a local office-mcp checkout.

By default this is read-only. --apply backs up server.py, then changes only
the exact JSON-style boolean tokens observed in its Python tool schema.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import shutil


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, help="User-owned local office-mcp checkout")
    parser.add_argument("--apply", action="store_true", help="Back up and patch the exact known tokens")
    args = parser.parse_args()

    root = Path(args.source_root).expanduser().resolve()
    target = root / "src" / "wps_slide_mcp" / "server.py"
    if not target.is_file():
        parser.error(f"WPS Slide MCP server not found: {target}")
    source = target.read_text(encoding="utf-8")
    replacements = {'"default":true': '"default":True',
                    '"default":false': '"default":False'}
    counts = {old: source.count(old) for old in replacements}
    if not any(counts.values()):
        print("No known true/false typo found; no change needed.")
        return
    print("Found:", counts, "in", target)
    if not args.apply:
        print("Read-only diagnosis. Re-run with --apply to back up and patch this local checkout.")
        return

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = target.with_name(target.name + ".before-skill-fix-" + stamp)
    if backup.exists():
        raise FileExistsError(backup)
    shutil.copy2(target, backup)
    updated = source
    for old, new in replacements.items():
        updated = updated.replace(old, new)
    target.write_text(updated, encoding="utf-8")
    print("BACKUP:", backup)
    print("PATCHED:", target)


if __name__ == "__main__":
    main()
