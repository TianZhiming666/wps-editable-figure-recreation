# Implementation playbook: reference image to editable WPS slide

## Reuse a live connection first

With live WPS MCP tools in the current context, scripts may perform source/asset/preflight work without connecting to WPS; use existing tools directly for drawing, queries, edits and export. render_scene.py, list_shapes.py and apply_edits.py each own a standalone stdio client and must not be launched beside that live connection. Actual connections require --standalone-session, only when there are no live MCP tools and the script is the sole controller. The renderer creates a new deck, so use it only before a target exists. Existing targets require in-place edits. --preflight-only never connects and needs no flag.

Execute these stages and retain their outputs. Use the in-place editing path for an existing presentation; use the JSON renderer for a new one. The public WPS MCP does not include this workstation's `draw_scene` extensions. The supplied reference is the only visual authority; old PPTX files, scenes, previews and audits are unverified drafts and cannot replace measuring or accepting the current task.

## Fresh-session input branches and blockers

- Start with `scripts\prepare_reference.py` to copy the attachment into the task directory and write `source-manifest.json`. PNG/JPEG inputs use Pillow; SVG is rasterized with cairosvg to a same-size `reference.png`, while the SVG source remains authoritative.
- Use an SVG-derived `reference.png` only for sampling, overlay, and audit. The final scene must split text, borders, lines, arrows, and feasible paths into native WPS objects. If a complex path can only be represented as an image, record that local editability limit; never paste a whole SVG/PNG as a full-slide picture and call it editable.
- PNG/JPEG inputs have no structured object tree. First build a current component inventory by regions, color connected components, and text/line/icon/container roles, recording visible bounds, layers, styles, and representation; OCR, vectorization, or image-layer tools produce candidates only and must be checked against the source before entering the scene. Never paste the whole raster as a full-slide picture.
- Before a raster scientific figure enters WPS, the inventory must also record each text block's visible glyph box, font class, size, weight, line spacing, baseline, and anchor; each line's solid/dash pattern, caps, arrow size, and connection anchor; each repeated stack's visible layer count, overlap offsets, label positions, and internal texture; and unobstructed RGB samples for every color role. Without OCR or structured source, zoom each region and transcribe/recheck text manually; never substitute semantically similar text or replace a dashed line with a solid one. Keep `ASSET_LOCKED` until these fields are complete.
- Run `scripts\raster_component_inventory.py <reference.png> <raster-component-inventory.json>` as a candidate index for background estimate, dominant role colors, foreground connected regions, and strong horizontal/vertical runs. It is a measurement aid, not a final decomposition; complete the inventory with visible text boxes and per-line baselines, title anchors, solid/dashed rhythm, arrow endpoints, occlusion order, and representation choices before entering `FULL_DRAFT`.
- For genuinely complex icons or textures, reviewed transparent local assets may record their source, target and non-editability limit. Keep text, labels, formulas, panels, lines and arrows native. Do not cover hidden or fill-colored text with a picture. An asset is not a font-mismatch fix, and coverage percentages do not prove editability.
- If the original path is stale, use a same-named candidate only when dimensions and SHA-256 match attachment evidence; otherwise write `BLOCKED_SOURCE` and do not enter `FULL_DRAFT`.
- `pres create` may return a zero-slide deck. After creation call `slide add`, verify `slide count` is 1, then draw. Before batch drawing, run a smoke check with one native rectangle, text, line, and directional arrow, save and export, and confirm coordinate and arrowhead behavior.
- For structured SVG, run `scripts\svg_to_wps_items.py <source.svg> <items.json>` first. It reads `viewBox` and converts recognizable rect/roundrect/ellipse/circle/polygon/polyline/text/line/path elements into sized scene objects, including separate arrowheads for `marker-end`. The output also contains `warnings`: embedded bitmaps, filters, CSS resources, or elements that cannot be reliably native must be turned into reviewed transparent assets or native reconstructions rather than silently dropped. Inspect styles and object counts, then use the current MCP's `draw_scene`/path extension or batch-convert the objects to `shape_add`; never deliver the unchecked JSON directly.
- For complex SVGs or figures containing `path`, `roundrect`, gradients, filters, or textures, do not use `render_scene.py` as the complete renderer; it covers only the basic scene objects. Use the current MCP `draw_scene`/path extension or batched `shape_add`/native WPS objects, activating the target deck once per batch. If a local region can only be represented as a picture, review its transparent asset first and record the editability limit.
- Keep the `items.json` coordinate, font-size, stroke-width, and arrow-size space identical to the WPS canvas. For a small source, the slide may use the source `W×H` points; for a large source or many objects, prefer a WPS-stable canvas around 960×540 points or smaller and uniformly scale every x/y/w/h, font size, stroke width, and arrow dimension, not only the outer frames. Export at the source pixel dimensions.
- If a `draw_scene` or COM batch fails, save the current target deck and record the last successful batch/object first; use roughly 20–60 objects per batch and run `shape_organize count/list`, `pres save`, and optionally an intermediate PNG export after each batch. On an RPC/transport error, stop retrying and follow the single-writer recovery flow in `mcp-setup.md`, reactivating the same target deck and resuming after the last successful object. Do not create a second deck or redraw successful batches.
- The first `pres save` may rename a temporary deck (for example, “演示文稿1”) to the target filename. After saving, call `pres list`/`pres get_properties` again and update the subsequent `presentation_name` with the returned full path or new name; continuing with the old temporary name can cause a COM unexpected error or target-not-found failure.

**Shortest runnable path:** connect to one WPS instance and identify the target deck in stage 0 → finish the whole-figure measurements and style ledger in stage 1 → prepare and accept every icon asset in stage 2 → run `render_scene.py --preflight-only` outside WPS for a basic scene → draw the complete figure once → keep later corrections in that deck. Use native MCP/COM operations in the first full drawing when the base renderer cannot represent complex shapes. For an existing PPTX, start with the in-place editing branch. Copy the scene template with:

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation'
Copy-Item (Join-Path $skillDir 'examples\basic-scene.json') '.\scene.json'
```

Use the sample card, label, swatches and line as the JSON syntax template. Each component is its own `objects` entry, ordered back-to-front. Save as UTF-8, perform the offline preflight, then draw the complete scene. The sample JSON is a syntax template; do not open another presentation just for calibration.

## 0. Connect and smoke test

1. Call `app info` and `pres list` on an already connected WPS MCP first; skip the local Python probe when both work. Only if no live connection exists, use [the MCP setup guide](mcp-setup.md) to find or install a server and run `scripts/probe_wps_mcp.py` for a read-only handshake; pass `--source-root <office-mcp checkout>` if the module exists only in that checkout. Do not reinstall a working connected server because the separate Python probe fails. If a public checkout fails with `NameError: name 'true' is not defined`, run the guide's read-only diagnostic and apply its backed-up narrow repair only when the diagnostic matches.
2. Check that the actual tool list includes `app`, `pres`, `slide`, `shape_add`, `shape_format`, `font` and `export`. Draw one representative object in the target deck, save it and export a PNG to verify the write path; `enabled`, a zero exit code or an open WPS window alone is insufficient.
3. Call `pres list` and match the target PPTX by `fullname`, not window title. Activate it if already open, and call `pres open` only if absent. Record slide size and back up an existing user PPTX before changes. Keep one target deck throughout the task rather than creating a presentation for each calibration or audit pass.

## 1. Measure the reference

Read the reference's exact pixel dimensions and sample an unobstructed ROI with the bundled script. Replace the four `--roi` values with the real top-left and bottom-right pixel coordinates; `--pixel X Y` samples one point:

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation'
& $wpsMcpPython -m pip install Pillow
& $wpsMcpPython (Join-Path $skillDir 'scripts\sample_reference.py') --image '.\reference.png' --roi 20 20 45 45
```

Use a top-left origin. For each component record `id`, type, visible `x/y/w/h`, z-order, container or connected objects, text, fill/stroke RGB, stroke width, font, representation and editability requirement. Record line endpoints and arrow direction separately. Measure repeated cards individually before deciding which offsets can be shared.

Choose an editable slide width, for example `slide_width_pt=960`, and calculate `k=slide_width_pt/reference_width_px`. Multiply reference positions, sizes, line widths and font sizes by `k` before passing them to WPS. Export the PNG at the reference's original pixel dimensions for direct comparison. The example width is configurable, not a universal target.

Sample background, borders, text, connectors and emphasis separately by repeating `sample_reference.py --roi` over unobstructed interior regions, not antialiased edges. For gradients, sample several ROIs along the lightness direction and record the variation instead of one color.

Record the RGB value, sampled location and visual role. Also record font metrics, stroke width and caps, dash, arrowhead size, corners, gradients and texture. Measure internal icon features separately from the icon's outer box. Before drawing, check component counts, every connector's direction, icon offsets relative to containers and text, and z-order; these are inputs to the first render, not deferred tasks.

## 2. Choose representation per component

- Use native WPS text, shapes and connectors for ordinary labels, cards, nodes, arrows and simple icons.
- Inspect the built-in WPS icon library for common pictograms. Accept only a close silhouette, internal spacing and stroke/fill match.
- For intricate icons, prefer an original vector or clean high-resolution asset. Do not enlarge a blurry crop. If generation is needed, constrain the silhouette, palette, texture, lighting and transparent edges to the reference and inspect at final size.
- Record every picture asset in the component inventory. Never use the whole reference as a slide background to simulate recreation.

For every detailed icon, record its source crop, target visible box, chosen representation, file path, source pixel dimensions, alpha channel and judgment of silhouette and texture. Extract and clean edges first where possible. If a low-resolution cutout loses meaningful detail, use that local reference crop to constrain a high-resolution reconstruction or generation of the same silhouette, internal structure, palette, lighting and texture. Compare the result beside the source crop at final displayed size. Redo a failed asset before drawing in WPS. Keep simple arrows, dots and connectors native.

For a picture in the base scene, use `"requires_alpha": true` for transparent icons and optionally `"min_source_scale": 2` to require a source at least twice the final display dimensions:

```json
{"id":"detail_icon","type":"picture","filepath":"assets/detail_icon.png","source_crop":[120,80,184,144],"x":120,"y":80,"w":64,"h":64,"requires_alpha":true,"min_source_scale":2}
```

The preflight script checks the file, real alpha and source dimensions. `source_crop` is the rectangle in the reference; when omitted it defaults to the target box. For a generated asset, supply that crop as image reference and request: “Reconstruct only this icon, preserving the outer silhouette, internal structure, stroke weight, palette, lighting and necessary texture; transparent background; add no text or new elements; enough resolution for a sharp final-size display.” A text-only prompt can yield a semantically similar but visually different icon.

Before the first WPS drawing, create a side-by-side sheet showing the source crop and the prepared asset on white and checkerboard backgrounds. Inspect silhouette, texture and transparent edges; redo weak assets now:

```powershell
& $wpsMcpPython (Join-Path $skillDir 'scripts\review_assets.py') --scene '.\scene.json' --reference '.\reference.png' --output '.\assets-review.png'
```

If there are no picture assets, the script prompts you to inspect native icon plans instead. For a detailed multi-component figure, have an independent visual-audit agent compare the reference, component inventory and asset sheet, reporting missing components, position, palette and texture problems. Repair P0/P1 findings before entering WPS. Start the full drawing only after all assets and native drawing plans are ready.

## 3. Render the complete figure after preflight

Copy [the basic scene example](../examples/basic-scene.json) into the task workspace and replace the canvas and objects. The `objects` array runs back-to-front and each `id` is unique. The base renderer supports `rect`, `oval`, `text`, `line`, `arrow` and `picture`. Position and font-size fields are reference pixels; colors are six-digit RGB. Use an actual asset path for `picture.filepath`. The output `.objects.json` maps semantic IDs to WPS shape names.

Inspect the current MCP's color parsing and known version behavior first; if red/blue reversal is established, use `--swap-rb` on the first full drawing rather than altering the measured palette. If uncertain, inspect representative objects in the first WPS preview and correct colors by group. If blank layout 12 is unavailable, the renderer tries layout 1 and removes its placeholders. The base script only handles ordinary rectangles, ovals, text, lines, arrows and pictures. A figure needing faithful freeform curves, gradients or detailed texture must use actual MCP/COM native objects or accepted assets in the first complete drawing instead of starting with a coarse outline.

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation'
$scene = '.\scene.json'
$renderer = Join-Path $skillDir 'scripts\render_scene.py'
& $wpsMcpPython $renderer --scene $scene --preflight-only
# After preflight and visual asset review, draw the complete scene once:
& $wpsMcpPython $renderer --scene $scene --output '.\figure.pptx' --preview '.\figure.png' --standalone-session
```

`--preflight-only` does not open WPS. It checks all object types, required coordinates, picture files, transparency and source resolution; it cannot judge whether an asset resembles the reference. If the MCP package is not installed into this Python, append `--source-root <office-mcp checkout>` to the actual rendering command; add `--swap-rb` if color reversal is established. The renderer creates the target presentation once through public base MCP tools and must produce a PPTX, WPS-exported PNG and `.objects.json`. Create complex effects through actual MCP/COM capabilities during the first complete drawing and record native object names; do not silently rasterize large sections.

## 4. Edit an existing PPTX or refine details

Make a recoverable copy first. The following helper calls `pres list` and matches the full path, activates an already-open target, and calls `pres open` only if absent. It then calls `shape_organize list`, writing each slide's names, types, geometry and optional text to JSON. It reads without saving changes. Use `properties.slide_width` as `canvas.slide_width_pt` in the edit file, and each target shape's `name` as `shape_name`:

```powershell
& $wpsMcpPython (Join-Path $skillDir 'scripts\list_shapes.py') --input '.\existing.pptx' --include-text --output '.\existing.shapes.json' --standalone-session
```

Append `--source-root <office-mcp checkout>` if this Python does not have the package installed. A deck created by the renderer also has an `.objects.json` map. Batch changes by type: use `shape_format set_position` for geometry, `set_fill`/`set_line` for colors, `text set` for copy, and `font` for typography.

Copy [the batch edit example](../examples/basic-edits.json) and change its `edits` array. Each item can use `id` with `.objects.json`, or a direct `shape_name`. Coordinates and font sizes remain reference-image pixels. For a new deck, run:

```powershell
$editor = Join-Path $skillDir 'scripts\apply_edits.py'
$edits = Join-Path $skillDir 'examples\basic-edits.json'
& $wpsMcpPython $editor --input '.\figure.pptx' --edits $edits --object-map '.\figure.objects.json' --in-place --preview '.\figure-v2.png' --standalone-session
```

For a user-supplied PPTX without a map, use `list_shapes.py` to find names, put `shape_name` in the edits, and omit `--object-map`. For coordinates measured in reference pixels, set `canvas.width_px` to the reference width and `canvas.slide_width_pt` to the existing slide width; the script converts them. For repeated corrections to one figure, use `--in-place` without `--output`: it backs up the source beside the input and saves in the already-open target deck. Use `--output` only when the user asks for a separate version. Give each preview a new filename, or explicitly use `--overwrite` to replace a preview. The underlying base MCP call pattern is:

```python
await session.call_tool("pres", arguments={"action": "activate", "name": presentation_name})
await session.call_tool("shape_format", arguments={
    "action": "set_position", "name_or_index": shape_name,
    "left": x_pt, "top": y_pt, "width": w_pt, "height": h_pt,
    "slide_index": 1,
})
await session.call_tool("pres", arguments={"action": "save"})
await session.call_tool("export", arguments={
    "action": "slide_image", "filepath": preview_png,
    "slide_index": 1, "img_width": reference_width_px,
    "img_height": reference_height_px,
})
```

Activate the explicit presentation before every save; omit `filepath` from `pres save` when editing in place. Only if the user requests a separate version and SaveAs is used, activate by the new filename next time. For missing objects, call `shape_add` and record the returned name; use available extensions or WPS COM for complex geometry. COM setters can silently fail, so inspect the WPS export. Consult [the WPS MCP notes](wps-mcp.md) for negative-direction lines, visible text bounds and fragile appearance styles.

## 5. Default independent audit and batch correction

After the first full WPS export, produce same-size overlay and difference images. These are internal inspection artifacts, not the finished deliverable; they help locate discrepancies, and the mean pixel difference is not an acceptance score:

```powershell
python (Join-Path $skillDir 'scripts\compare_previews.py') --reference '.\reference.png' --preview '.\preview.png' --overlay '.\overlay.png' --diff '.\diff.png'
```

Launch a separate visual-audit agent by default. Give it the reference, WPS preview, overlay, component inventory and editability requirements. Require measurements of visible text boxes, major icon boxes, note/card bounds, arrowhead bounds, stroke widths and representative colors rather than an overall impression. A concrete task prompt is:

> Compare `<reference>` and `<WPS-exported preview>` using `<overlay>` and `<component inventory>`. For each region, report the component ID, reference and preview pixel bounding boxes, difference, P0/P1/P2 severity, executable correction and acceptance judgment. Measure visible text boxes, major icon boxes, note/card bounds, arrowhead bounds, stroke widths and representative colors. Inspect text, color, stroke/arrow weight, internal icon details, texture, connections and editability. For a perfect, 1:1 or pixel-level request, mark position/width/height/baseline error above 2 px or 1.5%, arrowhead or stroke-width difference above 2 px, any representative color-channel difference above 5, visibly flattened gradients, or missing visible highlights/layer curves/textures/features as P1. Do not relabel a measured failure as P2 because the overall diagram is recognizable. Report only evidence-backed differences; do not edit the file.

P0 covers missing or misconnected elements, reversed directions and major text errors; P1 covers obvious position, size, color, stroke or texture differences; P2 covers small edge and optical details. Reject vague feedback that does not point to an actionable change. Aim for only P2 differences in the first full export. If P0/P1 remains, revisit the component, asset and style preparation, fix it and re-export rather than making major defects a routine later stage.

Audit text fields separately for direction and layout: measure each text box angle, visible bounds, per-line baseline, line spacing, insets, and alignment anchors to neighboring fields. Rotation of a sticky-note or card container must not be inherited by its text; unless the reference clearly requires it, field text stays horizontal with parallel baselines and no auto-fit-induced vertical drift. Mark angle differences above 1 degree, or text-box, baseline, or line-spacing differences above 2 px or 1.5%, as P1. The audit must identify whether the cause is container rotation, text rotation, font metrics, or an alignment anchor.

The main agent groups repeated issues and fixes each class in one batch. Avoid taking a new screenshot and moving each instance separately. After the last edit, save the same target deck and export the final PNG from WPS. Audit that exact PNG, focusing on prior failures and changed regions and scanning the whole slide for regressions. Any later edit invalidates the previous audit: re-export and update it. Continue while P0/P1 issues or measured threshold failures remain; pass only when the quantitative gates pass, material differences are resolved and native objects remain editable. If an audit agent says pass while overlay or measured boxes/samples exceed the gates, treat the evidence as failing and correct the deck. If separate agents are unavailable, perform the same structured comparison and disclose that it was not independent.

Save `audit-final.md` beside the deliverables as evidence of the audit actually performed. Invoke an available audit skill only if it fits static figure reconstruction; otherwise use the independent visual-audit agent above. A generic product-flow audit is not a substitute merely because its name contains "audit".

```markdown
# Final visual audit
- Reference: <absolute path>
- Final PPTX: <absolute path>
- Final WPS-exported PNG: <absolute path>
- PNG SHA-256: <actual Get-FileHash result>
Auditor-ID: <actual independent agent>
Execution-ID: <actual invocation record>
- Auditor: <actual independent agent; otherwise an uncertified draft>
- Audit skill/tool actually invoked: <name or none>
- Editability checks: <sampled objects and results>
- Findings: <component ID, source/preview location, P0/P1/P2, correction or residual for each>
Verdict: <PASS or FAIL; put reasons on the next line>
```

Get the hash with `Get-FileHash -Algorithm SHA256 '.\final-preview.png'`. Recompute it before handoff; a mismatch means the preview changed and must be audited again. A focused final audit still needs a whole-slide regression scan.

## 6. Evidence before delivery

Reopen the final PPTX in WPS and select sample text, a line and a representative shape or icon where present to verify editability against the component inventory. Rerun `list_shapes.py` if useful to verify actual names and shape count; the renderer's `native_objects` counts only objects it authored. Confirm the final WPS PNG, PPTX, `audit-final.md`, and object map or edit log exist; the audit hash matches the final PNG, the verdict is pass, and no P0/P1 remains unresolved. Explain each raster asset and its editability limit. Link the audit record at handoff, and list MCP, skills, plugins and audit methods actually used, along with residual differences. Do not claim pixel-level fidelity without rendered comparison evidence.

## Font calibration and exact colors

Isolate one text line without borders and run `scripts/match_font.py --image <reference.png> --roi X0 Y0 X1 Y1 --text <transcription> --font <candidate.ttf> --output <font-match.json>`. Repeat `--font` or use `--font-dir`. Record actual family, size and glyph bounds; export a representative WPS label to confirm width, strokes and baseline. If a font exists only inside an application dependency, check provenance/license and register it as needed, then verify WPS uses it. Merely naming an unavailable font is insufficient. Do not rasterize text.

Quantized colors only identify groups. Sample exact fill, stroke and text RGB from unobstructed source regions and record their coordinates. Fully transparent pixels are not foreground; composite transparent sources onto the documented background before analysis.


## Final evidence mode

In addition to the Markdown report, follow [delivery-evidence.md](delivery-evidence.md) for audit-evidence.json binding the exact source, final PNG, PPTX and independent report hashes. Run verify_delivery.py. Freeze audited files or supply immutable snapshots. Self-review without independent capability remains an uncertified draft; never invent an auditor identity or passing fields.


## Matching boxes is not matching typography

One figure may mix families. Calibrate body, bold questions, headings, legends, variables and writing systems as separate roles. Candidate ranking is not final proof. In the first real WPS calibration compare internal glyph partitions, representative counters, spacing, stroke coverage and integrated darkness as well as overall bbox/baseline. Multi-threshold or high-resolution resampling can distinguish antialiasing from geometry, but consistently thin or spread-out letterforms are a real mismatch. Do not compensate for a wrong family using extreme tracking.


## Standalone target lock and UTF8

The renderer locks one target in .wps-target.json beside the scene after first creation. Revise through apply_edits --input <same target> --in-place or the same MCP. Do not rerun creation as figure-v2/figure-v3 to fix color/styles; --overwrite does not bypass the lock. Read Chinese resources with Get-Content -Encoding UTF8 or Python -X utf8 rather than interpreting mojibake.


## Cumulative text drift

For each family/weight/language role, calibrate the longest source line rather than the shortest label. Run scripts/measure_text_drift.py --reference <reference.png> --preview <WPS-export.png> --roi X0 Y0 X1 Y1 --output <text-drift.json>. Isolate that line without borders/icons. The output provides candidate run centroids, drift slope and end displacement; unequal counts require manual correspondence/ROI review. Repeat --core-threshold 0.35, 0.5 and 0.65 as diagnostics. Persistent same-direction cumulative displacement across thresholds is not pure AA merely because the outer bbox differs only 1–2 px. Verify actual font, natural advances and size before tracking compensation.


## Mixed-script runs and fallback fonts

Latin letters, digits, punctuation, CJK/Korean glyphs and math symbols on one line may use different faces. A pure CJK sample does not establish the correct digit/ellipsis font. Calibrate a representative line containing the actual script mixture, measuring each run and baseline. Prefer one native text box with MCP font start/length range formatting for measured faces/weights; verify WPS Font.NameFarEast fallback where needed. Check the live API indexing convention and UTF16 length rather than assuming Python indices. Split into several native text boxes on one measured baseline only if the interface cannot preserve runs. Do not distort glyphs to fit a total width. Calibrate legends/bold headings, subscripts and mixed body text separately before full drawing.


## Stroke centers, arrowheads and dash rhythm

Run scripts/measure_stroke_profile.py --reference <source> --preview <export> --roi X0 Y0 X1 Y1 --axis x --output <stroke-profile.json>; use --axis y near vertical. Isolate the same segment without labels/corners/heads. The tool gives multi-threshold centerline/slope/normal-displacement and dash-run/period/phase candidates, never automatic visual PASS. Curves need several local ROIs and heads separate tip/notch/size checks. fitted_period_px can expose a noninteger source cadence hidden by median pixel run lengths. Match on/off lengths, phase and caps, then verify the real WPS export. Use native line segments or verified DrawingML custom dashes when built-in styles drift.

## Style calibration gate before FULL_DRAFT

Before drawing the whole figure, create `calibration-matrix.json` with `text_checks`, `stroke_checks` and `fill_checks`. Text rows record `component_id`, `source_roi`, exact text, style signature, reference visible bounds, WPS test object, export hash, thresholds, glyph counts on both sides, bounds/baseline/cumulative-drift errors and `pass`. Stroke rows record `component_id`, `source_roi`/`axis`, style signature, WPS test object, export hash, reference/export fitted periods, on/off lengths, maximum accumulated phase error, centerline/endpoint errors, cap and `pass`. Fill rows record the role, solid/gradient/texture classification, source/export RGB samples, gradient direction/stops and `pass`. A text signature includes actual family, size, weight, italic, script/run makeup and line spacing; a stroke signature includes width, cap and solid/dash on/off rhythm. Calibrate each distinct signature; do not substitute another style merely because it shares a semantic label or nearby color.

For each text signature, test its widest actual label; if mixed-script runs exist, include a real line with that combination. Put the exact text in a native temporary object at the corresponding source ROI coordinates in the same target deck, export through WPS, and measure visible glyph bounds, baseline, natural per-character advances and first-glyph-anchored cumulative drift. Run `measure_text_drift.py` and review at least three core thresholds; manually confirm glyph correspondence when detected counts differ. Targets: bounds within 2 px, baseline within 1 px, stable cumulative drift within 1.5 px, with no clipping, fallback substitution or real weight mismatch. Resolve threshold-sensitive edges with uniform high-resolution export or glyph/ink evidence rather than assuming a pass.

For each stroke signature, test its longest actual path. For dashes, use `measure_stroke_profile.py` to fit period and check on/off length, phase, centerline, endpoints and caps. Calculate accumulated phase error across the longest path; target at most 1 px, with centerline and arrow endpoint deviation at most 1 px. If a WPS built-in style misses the target, replace it in the sample with native segmented lines/compound freeforms and export again. Check the start/end and near-arrow local slope of every distinct path separately; a style sample does not certify other path geometries.

For thin lines and arrow shafts, isolate several perpendicular cross-sections away from labels/intersections. Normalize coverage against local background and stroke colors; compare multi-threshold core width, centerline and integrated equivalent width. A matching centerline does not establish matching weight. Stable equivalent-width differences around 15% or more across samples require classification and correction even below 2 px absolute difference; one ink statistic alone does not prove real weight mismatch. Trace coverage boundaries or reconstruct measured centerline plus width: connecting dark pixel centers into closed paths can shrink strokes. Calibrate simple arrows with native lines/closed geometry first and preserve each measured stroke width instead of globally thickening.

For every fill role, sample unobstructed interiors along both axes. Distinguish a real gradient/shadow/texture from compression noise before modeling a continuous color change. Use native gradients and compare several source/export stop locations rather than substituting a midpoint, cluster color or single RGB sample. Keep flat source regions flat and preserve actual local texture through the asset branch. Bind all checks to export hashes before recording `STYLE_CALIBRATION_PASSED` and entering `FULL_DRAFT`. Failed or unmeasurable items stay in calibration; remove temporary objects from the same target deck before full drawing.
