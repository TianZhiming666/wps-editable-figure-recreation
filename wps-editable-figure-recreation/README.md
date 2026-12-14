# WPS Editable Figure Recreation

A reusable Codex skill for recreating reference graphics as editable slides in WPS Presentation. The [implementation playbook](references/implementation.md) gives runnable commands for measuring a reference, rendering native shapes, listing and editing existing objects, comparing previews, and auditing the result. The [MCP setup guide](references/mcp-setup.md) covers acquisition, configuration, live verification and a narrow repair for one observed public-server startup error.

## Install

Copy this directory to your Codex skills directory, preserving `SKILL.md`, `references/`, `examples/` and `scripts/`. Ask Codex to use `wps-editable-figure-recreation` with a reference graphic and your editability requirements.

## Requirements

- Windows with WPS Presentation installed.
- A working WPS slide MCP connection with native shape, text, document save, and image export operations.
- Access to the reference image and output files.

This package contains workflow instructions, not an MCP server. Verify available tool schemas and current WPS behavior before applying the implementation notes. Audit the first full WPS export and the final export after the last edit; use a separate audit agent when available and save `audit-final.md` for the final preview. Image generation requires its respective tool.

## Output

An editable PPTX, a preview exported from WPS, the matching final audit record, and a short account of any remaining fidelity or editability limits. Simple geometry stays native; intricate assets may be inserted only after checking their fidelity and quality.

The workflow is reference driven and does not assume one diagram, research topic, icon set, or computer path. After each verified drawing, it checks for reusable lessons and updates the authorized local skill or an optional domain profile when the evidence supports a durable rule. Keep user-specific content in task files and domain-specific conventions in optional profiles.
