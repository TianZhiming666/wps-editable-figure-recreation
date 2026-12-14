# Machine-checkable delivery evidence

`verify_delivery.py` checks evidence consistency and PPTX structure; it cannot prove visual equivalence, real WPS provenance or auditor identity. Run a real read-only independent visual audit first and retain the actual invocation record. Never invent a PASS, hide a finding or fabricate auditor identity to satisfy the program.

Keep source-manifest.json, figure.pptx, the latest WPS preview.png, independent audit-final.md and audit-evidence.json together. The independent report must contain these exact standalone fields, using actual invocation values:

```text
Auditor-ID: <actual independent agent>
Execution-ID: <actual audit execution record>
Verdict: PASS
```

Write PASS only after no unresolved P0/P1 remains. Pending, FAIL and unknown are not passing. The report measures source/preview component bounds, colors, strokes, textures and native editability. Every later edit invalidates the old audit. Freeze the files during an audit or provide immutable audit snapshots.

Evidence schema (paths relative to this JSON; compute every SHA-256 from actual files):

```json
{
  "schema_version": 1,
  "task_id": "<source-manifest task_id>",
  "source_manifest": "source-manifest.json",
  "artifacts": {
    "source": {"path": "<raw source absolute path>", "sha256": "<source hash>"},
    "png": {"path": "preview.png", "sha256": "<final export hash>"},
    "pptx": {"path": "figure.pptx", "sha256": "<final PPTX hash>"},
    "audit": {"path": "audit-final.md", "sha256": "<independent report hash>"}
  },
  "auditor": {
    "agent_id": "<actual independent agent>",
    "main_agent_id": "<writer agent>",
    "role": "independent",
    "execution_id": "<actual audit execution record>",
    "report_sha256": "<independent report hash>"
  },
  "verdict": "PASS",
  "unresolved": {"P0": 0, "P1": 0},
  "findings": [],
  "visual_audit": {"completed": true, "reference_compared": true, "whole_slide_checked": true, "quantitative_gates_passed": true},
  "wps": {"save_verified": true, "export_verified": true},
  "editability": {"checked": true, "objects": [{"key": "1:2", "result": "PASS"}, {"key": "1:3", "result": "PASS"}]},
  "assets": []
}
```

Keys use `slide_index:OOXML_shape_id`, taken from `p:cNvPr/@id` in the slide XML or `inspect_pptx()` output. Sample each category actually present; typical figures include native text and shapes/connectors, while absent source categories require the N/A declaration below. The writer must also verify representative objects through WPS. Without an independent agent, a disclosed self-audited draft may be supplied, but must not be counted as a passing independent cold test.

Register each actual p:pic separately in assets:

```json
{"key":"1:40","purpose":"complex_icon","semantic_replacement":false,"must_remain_editable":false,"media_sha256":"<embedded media hash>","source_sha256":"<raw source hash>","source_crop":[100,60,160,120],"non_editable_detail":"Only this complex icon texture is raster; text, labels and main structure remain visibly native"}
```

Allowed purposes are complex_icon, decorative_icon and texture. `semantic_replacement:false` means no raster substitution of required editable text, formulas or main structure. Hidden/fill-colored text, upper-layer images covering native text, whole-slide images and large mosaics fail. Lower-layer images beneath visible native text are valid. Upper-layer overlap remains conservative: crop transparent padding tightly rather than disabling checks or moving required source positions.

```powershell
python -X utf8 <skill>/scripts/verify_delivery.py --png <preview.png> --pptx <figure.pptx> --audit <audit-final.md> --evidence <audit-evidence.json>
```

A resolved finding may use `{"component_id":"label","severity":"P1","status":"resolved"}` only after a real final recheck. Never mark an unresolved defect resolved. For skill evaluations also preserve the full skill snapshot, raw source hash, short prompt, clean-context method and actual invocation log. An old result or parent-repaired figure is not a cold-test success.


## Absent source categories and valid layering

Require and sample only categories actually present in the source. For a label-free geometry figure use editability.not_applicable: ["text"] and a standalone audit line Not-Applicable-text: <actual reason>. For a text-only source use ["shape"] and Not-Applicable-shape. Do not add objects absent from the reference to satisfy the validator. A category present in the PPTX cannot be declared N/A.

A registered local icon/texture below visibly native text is a valid layering arrangement. The validator distinguishes drawing order. An image above and covering text is still rejected; hidden text does not rescue editability. Tighten transparent padding for conservative upper-layer overlap checks without moving required source positions.


## Offline pre-release regression

Run python -X utf8 -m unittest discover -s <skill>/tests. Tests use temporary synthetic fixtures and prohibit helper server startup. They validate structure and sole-connection CLI boundaries, not real WPS visual acceptance. Pillow, python-pptx and existing MCP script dependencies are required.
