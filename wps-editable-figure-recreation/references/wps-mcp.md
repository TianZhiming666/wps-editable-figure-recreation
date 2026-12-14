# WPS MCP implementation notes

These are WPS/MCP failure modes observed in one figure reconstruction. Verify each behavior on the current WPS/MCP version before applying a workaround.

## Connection discovery and local launch

- For first-time installation and cross-machine configuration, read [the WPS MCP acquisition and configuration guide](mcp-setup.md). Do not copy this computer's Python, repository, or user-directory paths into generic setup steps.
- Check available WPS MCP tools or Document Control sessions first. If the latter has no WPS session, inspect registered Codex MCP servers and a local WPS slide MCP project with its dependencies. The absence of one connection entry point does not establish that WPS cannot be controlled.
- For a local Python-module server, use a Python environment with `mcp` and `pywin32`, and launch `StdioServerParameters(command=sys.executable, args=["-m", "wps_slide_mcp.server"], env=...)`. Set `PYTHONPATH` in `env` to that project's `src` directory and `PYTHONIOENCODING=utf-8`. Initialize with `stdio_client` and `ClientSession`, call `list_tools`, then make a read-only `app` info or `pres` list call. Discover the project path on the current machine; do not copy another user's absolute path.
- To expose the server to new Codex windows automatically, register the Python command, module arguments and `PYTHONPATH` in the user's Codex MCP configuration. Open a new window or session and verify that the server is enabled. Registration and a live handshake are separate checks.
- If no runnable WPS MCP server exists locally, explain the missing connection requirement while preserving the requested WPS-editable deliverable; do not silently substitute offline PPTX authoring.

## Coordinate and geometry checks

- WPS `AddLine` may lose a negative x or y extent. A line intended to point left/up appeared right/down. Build the segment with minimum and maximum endpoint coordinates, then use horizontal and/or vertical `Flip` to restore the requested direction. Render a directional probe before drawing the diagram.
- Some WPS COM freeform cubic `AddNodes` calls distorted control points. Sampling the cubic into short native freeform line segments preserved editable path geometry in that environment. Check curve smoothness at the final display size.
- Bezier control points are not visible curve extrema. Measure the reference's visible curve and use a fitted curve or a sampled ellipse where appropriate; tiered artwork can have unequal spacing and different depths. Keep surface shading and shallow lip shadows aligned with those curves instead of applying one fill to the whole object.
- Object `Left`/`Top` values did not equal visible text glyph bounds. Position text using `TextRange.BoundLeft`, `BoundTop`, and measured width after formatting. In the observed environment a vertical font ascent correction near `0.235 * Font.Size` improved alignment; measure this locally rather than assuming it universally.
- Bind to `Presentations.Item(presentation_name)` or equivalent explicit document reference during batches. Relying on `ActivePresentation` once placed an object into another open document when WPS changed foreground focus.

## Appearance checks

- Some gradient, shadow, round-rectangle radius, and custom dash setters silently did nothing through COM. Compare the exported WPS preview, not the setter return value. If necessary, save, patch only the affected DrawingML records in the PPTX, reopen in WPS, then render again. Keep the visible shape native and editable.
- Rounded line ends can differ from the reference even when the line width matches. Check the rendered endpoints; DrawingML `a:ln cap="rnd"` preserved native round caps in the observed WPS version. Verify the final effect and ordinary save persistence locally.
- After a native-style DrawingML patch, reopen through a fresh MCP session if the previous COM connection became stale. For fragile appearance changes, save once in WPS and inspect the resulting package to confirm that the gradient or cap survived.
- When replacing a picture's embedded media, preserve the existing picture object, slide relationship, geometry, name, and z-order. Reopen the edited package in WPS and export a fresh preview. Verify that no other picture sharing that media entry changed unexpectedly.
- A transparent asset must have a real alpha channel. Inspect edges against white and colored backgrounds at the final displayed size. Adjacent source elements can contaminate a tight crop.

## Source-quality hierarchy

1. Original editable or vector asset that matches the reference.
2. Faithful traced/reconstructed vector path with explicit comparison to the source.
3. Original embedded raster or generated high-resolution asset, selected by actual resolution and fidelity to the reference.
4. Clean source raster crop only if its displayed size remains acceptably sharp.

Use native editable shapes for components the target application can reproduce faithfully. Use a faithful asset for intricate artwork when native shapes would alter its appearance. Decide per component from the reference and explain material editability limits in the deliverable.

## Object fields for the measured draw_scene extension

Use this only when the live tool list exposes the extension. Its items differ from base render_scene.py: use `kind/name/weight`, not `type/id/stroke_width`. Paths use M/L/C nodes; close with a final L to the initial point rather than unsupported Z. Coordinates below are in the current WPS point space. The extension includes a legacy fixed text-ascent compensation, so returned BoundTop is not proof of the visible pixel top; calibrate via an export.

```json
[
  {"kind":"rect","name":"panel","x":10,"y":10,"w":120,"h":50,"fill":"EDF3F8","stroke":"243443","weight":1},
  {"kind":"roundrect","name":"card","x":15,"y":15,"w":110,"h":40,"radius":5,"fill":"EDF3F8","stroke":"243443","weight":1},
  {"kind":"text","name":"label","x":30,"y":25,"text":"Example","font":"Arial","size":14,"color":"243443"},
  {"kind":"line","name":"edge","points":[130,35,170,35],"stroke":"243443","weight":1,"arrow":true},
  {"kind":"path","name":"triangle","path":[["M",170,30],["L",180,35],["L",170,40],["L",170,30]],"fill":"243443"}
]
```


## Newly installed fonts and host caching

Observed behavior: registering a font while WPS is running can leave exports using fallback glyphs even when Font.Name reports the requested face. If real WPS width/glyphs disagree with the actual font file, do not compensate with tracking or distorted scaling. Verify installation/registration and license, then recalibrate. Only after saving task content and confirming no other user decks are open, close this target, normally exit the task-owned WPS host, restart, re-handshake MCP, reopen the same target and export a calibration. Do not kill unverified processes or discard unsaved work. With other user decks present, preserve them and report the font-cache limit instead of restarting all WPS. Host restart can stale the COM reference; follow sole-writer recovery in mcp-setup.
