# WPS Editable Figure Recreation

[简体中文](README.md) | **English**

Recreate model architectures, algorithm flowcharts and system diagrams from computer science papers as editable PPTX slides. Codex uses the WPS Presentation MCP server to draw, compare and refine the figure in a single presentation.

**[English Skill](wps-editable-figure-recreation/SKILL.md) · [Download ZIP](https://github.com/TianZhiming666/wps-editable-figure-recreation/archive/refs/heads/main.zip)**

## Quick start

1. On Windows, install WPS Presentation, Codex and Python 3.10 or later.
2. Extract the ZIP and copy the entire `wps-editable-figure-recreation` folder into `%USERPROFILE%\.codex\skills\`. Check that `SKILL.md` sits directly inside the copied folder.
3. Run `python -m pip install pillow numpy mcp` in the Python environment used by the helper scripts. SVG input also requires CairoSVG and its runtime dependencies. For a PDF, export the figure as a PNG or SVG at its original aspect ratio.
4. Follow the [WPS MCP setup guide](wps-editable-figure-recreation/references/mcp-setup.md) to install and connect the server. Open a new Codex session and verify the connection. WPS Presentation and the MCP server are separate installations.
5. Attach a clear reference image to a new chat and enter the following prompt.

> Use $wps-editable-figure-recreation to recreate this diagram in WPS as an editable PPTX.

## Outputs and limitations

- **Editable PPTX**. The workflow uses native WPS objects for text, lines, arrows and basic shapes where possible. Complex icons and textures may remain embedded images. The delivery notes identify which parts you can edit.
- **WPS preview and audit record**. The review covers fonts, colors, positions, line widths and connections. When available, a separate agent compares the exported slide with the reference by default.
- **Beta status**. Fidelity depends on source quality, available fonts, diagram complexity and local tools. The automated tests check the helper scripts and delivery evidence. Review the WPS export to judge the visual match for each figure.

[Implementation notes](wps-editable-figure-recreation/references/implementation.md) · [Research figure profile](wps-editable-figure-recreation/references/domain-profiles/research-figure.md) · [Fresh chat evaluation](wps-editable-figure-recreation/references/fresh-chat-evaluation.md)
