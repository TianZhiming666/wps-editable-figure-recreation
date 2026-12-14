"""Synthetic offline gate tests; fixture audit fields are not delivery evidence."""

import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Pt


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verify_delivery_under_test", ROOT / "scripts" / "verify_delivery.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
MODULES = [(ROOT.name, module)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


class FigureStructureGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wps-verify-fixture-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.serial = 0

    def fixture(self, kind, *, na=True, explanation=True, samples=True, invisible=None, false_na=False):
        self.serial += 1
        root = self.base / str(self.serial)
        root.mkdir()
        source, preview, icon = (root / name for name in ("source.png", "preview.png", "icon.png"))
        for path, size, rgb in ((source, (100, 100), "white"), (preview, (100, 100), "white"), (icon, (30, 30), "gray")):
            Image.new("RGB", size, rgb).save(path)
        prs = Presentation()
        prs.slide_width = prs.slide_height = 1000000
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        checked, asset_entries, missing = [], [], []

        def add_picture():
            picture = slide.shapes.add_picture(str(icon), 100000, 100000, 300000, 300000)
            asset_entries.append({
                "key": f"1:{picture.shape_id}", "purpose": "texture", "semantic_replacement": False,
                "must_remain_editable": False, "media_sha256": digest(icon), "source_sha256": digest(source),
                "source_crop": [10, 10, 40, 40], "non_editable_detail": "Synthetic local texture fixture only",
            })

        def add_text():
            text = slide.shapes.add_textbox(150000, 150000, 200000, 100000)
            run = text.text_frame.paragraphs[0].add_run()
            run.text = "Label"
            run.font.size = Pt(8)
            run.font.color.rgb = RGBColor.from_string("FFFFFF" if invisible == "same-color" else "000000")
            if invisible == "hidden":
                text._element.xpath(".//p:cNvPr")[0].set("hidden", "1")
            checked.append({"key": f"1:{text.shape_id}", "result": "PASS"})

        def add_shape():
            shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 600000, 600000, 200000, 200000)
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor.from_string("AAAAAA")
            checked.append({"key": f"1:{shape.shape_id}", "result": "PASS"})

        if kind in ("below", "above"):
            if kind == "below":
                add_picture()
            add_text()
            if kind == "above":
                add_picture()
            add_shape()
        elif kind == "geometry":
            add_shape()
            missing = ["text"]
        elif kind == "text":
            add_text()
            missing = ["shape"]
        elif kind == "picture":
            add_picture()
            missing = ["text", "shape"]
        else:
            raise AssertionError(kind)
        deck = root / "figure.pptx"
        prs.save(deck)
        audit = root / "audit-final.md"
        report = "# Synthetic test fixture, not a real visual audit\nAuditor-ID: offline-fixture-auditor\nExecution-ID: offline-fixture-run\nVerdict: PASS\n"
        if explanation:
            report += "".join(f"Not-Applicable-{category}: The synthetic reference contains no {category}; none was added.\n" for category in missing)
        audit.write_text(report, encoding="utf-8")
        manifest = root / "source-manifest.json"
        write_json(manifest, {"task_id": "synthetic-offline-test", "source": str(source), "source_sha256": digest(source), "width_px": 100, "height_px": 100, "reference_png": str(source), "reference_png_sha256": digest(source)})
        evidence_path = root / "audit-evidence.json"
        evidence = {
            "schema_version": 1, "task_id": "synthetic-offline-test", "source_manifest": str(manifest),
            "artifacts": {key: {"path": str(path), "sha256": digest(path)} for key, path in (("source", source), ("png", preview), ("pptx", deck), ("audit", audit))},
            "auditor": {"agent_id": "offline-fixture-auditor", "main_agent_id": "offline-fixture-writer", "role": "independent", "execution_id": "offline-fixture-run", "report_sha256": digest(audit)},
            "verdict": "PASS", "unresolved": {"P0": 0, "P1": 0}, "findings": [],
            "visual_audit": {"completed": True, "reference_compared": True, "whole_slide_checked": True, "quantitative_gates_passed": True},
            "wps": {"save_verified": True, "export_verified": True},
            "editability": {"checked": True, "objects": checked if samples else []}, "assets": asset_entries,
        }
        if na:
            evidence["editability"]["not_applicable"] = missing + (["text"] if false_na else [])
        write_json(evidence_path, evidence)
        return SimpleNamespace(png=preview, pptx=deck, audit=audit, evidence=evidence_path)

    def test_picture_below_text_is_legal_and_order_is_recorded(self):
        for name, module in MODULES:
            with self.subTest(skill=name):
                result = module.verify(self.fixture("below"))
                self.assertLess(result["pictures"][0]["z_order"], result["texts"][0]["z_order"])
                self.assertGreater(result["native"][0]["z_order"], result["texts"][0]["z_order"])

    def test_covering_picture_and_invisible_text_still_fail(self):
        for name, module in MODULES:
            with self.subTest(skill=name, case="picture-above"):
                with self.assertRaisesRegex(ValueError, "raster-covered text"):
                    module.verify(self.fixture("above"))
            with self.subTest(skill=name, case="no-native-objects"):
                with self.assertRaisesRegex(ValueError, "no visible native text or editable shapes/connectors"):
                    module.verify(self.fixture("picture"))
            for invisible in ("hidden", "same-color"):
                with self.subTest(skill=name, case=invisible):
                    with self.assertRaisesRegex(ValueError, "hidden shape|same-color/nearly invisible"):
                        module.verify(self.fixture("text", invisible=invisible))

    def test_geometry_only_requires_missing_text_explanation_and_shape_sample(self):
        for name, module in MODULES:
            with self.subTest(skill=name, case="valid"):
                result = module.verify(self.fixture("geometry"))
                self.assertEqual(len(result["texts"]), 0)
                self.assertEqual(len(result["native"]), 1)
            for options, message in (({"na": False}, "not_applicable"), ({"explanation": False}, "Not-Applicable-text"), ({"samples": False}, "sample.*shape")):
                with self.subTest(skill=name, options=options):
                    with self.assertRaisesRegex(ValueError, message):
                        module.verify(self.fixture("geometry", **options))

    def test_text_only_requires_missing_shape_explanation_and_text_sample(self):
        for name, module in MODULES:
            with self.subTest(skill=name, case="valid"):
                result = module.verify(self.fixture("text"))
                self.assertEqual(len(result["texts"]), 1)
                self.assertEqual(len(result["native"]), 0)
            for options, message in (({"na": False}, "not_applicable"), ({"explanation": False}, "Not-Applicable-shape"), ({"samples": False}, "sample.*text"), ({"false_na": True}, "present.*text.*not_applicable")):
                with self.subTest(skill=name, options=options):
                    with self.assertRaisesRegex(ValueError, message):
                        module.verify(self.fixture("text", **options))


if __name__ == "__main__":
    unittest.main(verbosity=2)
