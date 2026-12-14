# Research-figure recreation profile

Read this profile when the input is a scientific figure from a paper, report, experiment, or technical document. It covers flow and architecture diagrams, statistical charts, tables and legends, structural schematics, composite figures, and biology/chemistry schematics without binding the workflow to one layout or icon set.

## Task model

1. Classify the figure family first: flow/architecture, chart, table/legend, structural schematic, composite, or hybrid. Record the canvas, panel grid, reading direction, hierarchy, and repeated units.
2. Build a component inventory for this figure only: background, panels, titles, body text, equations, data marks, axes, legends, connectors, arrows, nodes, icons, textures, and shadows. Record each visible bound, anchor, style, text, color role, layer, and representation. Never copy component names, coordinates, colors, or offsets from another figure.
3. Separate scientific semantics from visual representation. Variables, units, subscripts, Greek letters, arrow direction, legend mappings, and color meaning are content constraints; font, stroke, corner radius, shadow, texture, and spacing are style constraints. Do not change content when replacing an approximate icon or applying auto-fit.

## Editable representation choices

- Use native WPS objects for text, equations, axes, grids, borders, ordinary connectors, arrows, rectangles, circles, nodes, and legend swatches.
- Prefer native freeform paths for complex symbols when a reliable vector path exists. Parse and inspect SVG paths, curves, and markers instead of trusting semantic names.
- Use a high-resolution local asset with real transparency only for bitmap or texture detail. Record its reference crop, visible target box, source resolution, and sharpness check. Never paste the whole scientific figure as a picture.
- Reuse a WPS library icon only when silhouette, internal spacing, stroke weight, and visual proportion are close enough; semantic similarity is not visual evidence.

## Scientific-figure style measurement

- Record font and equation size, weight, baseline, subscripts/superscripts, line spacing, rotation, and insets separately; container rotation does not rotate its text automatically.
- Record line and arrow color, width, caps, joins, dash rhythm, arrow length/width, and endpoints. Smoke-test horizontal, vertical, diagonal, and reverse-direction connections.
- Sample unobstructed colors by role: background, panel, border, text, connectors, data series, emphasis marks, and legend. Sample gradients, translucency, and textures at multiple positions; do not replace role-by-role calibration with a global saturation reduction.
- For strict recreation, reproduce only shadows/highlights actually present in the source. Add restrained container shadows only when the current user explicitly requests beautification/depth, and record that as a style change. A past enhancement preference is not a default for unrelated recreations.
- Check repeated units individually. Do not assume equal spacing or identical insets; chart ticks, labels, and legend alignment lines are independent components.

## First pass and audit

Finish the figure-family decision, component inventory, style ledger, and asset ledger before the first complete drawing. The first WPS export should contain all semantic components and required textures; later rounds should address only evidence-backed fine differences. The audit must cover the full page and report positions, text/equations, stroke/arrow geometry, colors/textures, legend mapping, editability, and residual differences by region. Do not lower the gate for other scientific figures because one prior figure had an easy local fix.

Keep source coordinates, font sizes, and stroke widths in one coordinate space when mapping structured SVG or scene data to WPS. If a COM batch fails, continue by region or about 20–60 objects in the same deck and check object count and representative text after each batch; a one-panel export must never be treated as an audited full draft.

The audit agent reads only exported files and images. It must not start WPS or a second COM connection; all WPS writes stay with the main agent to avoid MCP processes competing for one deck.
