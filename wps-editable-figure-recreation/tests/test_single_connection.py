"""Offline CLI regression checks; child interpreters cannot start processes."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOTS = [Path(__file__).resolve().parents[1] / "scripts"]

HARNESS = r'''
import runpy
from pathlib import Path
import sys

def prohibit_server_process(event, args):
    if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec", "os.spawn"):
        raise RuntimeError("OFFLINE_GUARD_SERVER_START")

sys.addaudithook(prohibit_server_process)
target, arguments = sys.argv[1], sys.argv[2:]
sys.path.insert(0, str(Path(target).parent))
sys.argv = [target, *arguments]
runpy.run_path(target, run_name="__main__")
'''


class StandaloneSessionCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wps-offline-cli-")
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)
        self.scene = self.work / "scene.json"
        self.scene.write_text(json.dumps({
            "canvas": {"width_px": 40, "height_px": 20},
            "objects": [{"id": "box", "type": "rect", "x": 1, "y": 1, "w": 10, "h": 10}],
        }), encoding="utf-8")
        self.edits = self.work / "edits.json"
        self.edits.write_text(json.dumps({
            "canvas": {"width_px": 40, "height_px": 20},
            "edits": [{"shape_name": "box", "x": 2}],
        }), encoding="utf-8")
        self.deck = self.work / "input.pptx"
        self.deck.write_bytes(b"offline input; never opened by WPS")

    def invoke(self, root, name, args):
        return subprocess.run(
            [sys.executable, "-X", "utf8", "-c", HARNESS, str(root / name), *map(str, args)],
            cwd=self.work, capture_output=True, text=True, encoding="utf-8", timeout=15,
        )

    def operations(self, missing=False):
        scene = self.work / "missing.json" if missing else self.scene
        deck = self.work / "missing.pptx" if missing else self.deck
        return [
            ("render_scene.py", ["--scene", scene, "--output", self.work / "render.pptx", "--preview", self.work / "render.png"]),
            ("apply_edits.py", ["--input", deck, "--edits", self.edits, "--output", self.work / "edited.pptx", "--preview", self.work / "edited.png"]),
            ("list_shapes.py", ["--input", deck, "--output", self.work / "shapes.json"]),
        ]

    def test_no_opt_in_rejects_before_server_start(self):
        # Removing the CLI gate would reach the prohibited process boundary.
        for root in ROOTS:
            for name, args in self.operations():
                with self.subTest(root=root.parent.name, script=name):
                    result = self.invoke(root, name, args)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertIn("--standalone-session", result.stderr)
                    self.assertNotIn("OFFLINE_GUARD_SERVER_START", result.stderr)
        self.assertFalse((self.work / "render.pptx").exists())
        self.assertFalse((self.work / "edited.pptx").exists())
        self.assertFalse((self.work / "shapes.json").exists())

    def test_help_is_offline_and_documents_opt_in(self):
        for root in ROOTS:
            for name, _ in self.operations():
                with self.subTest(root=root.parent.name, script=name):
                    result = self.invoke(root, name, ["--help"])
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("--standalone-session", result.stdout)

    def test_preflight_does_not_require_opt_in(self):
        for root in ROOTS:
            with self.subTest(root=root.parent.name):
                result = self.invoke(root, "render_scene.py", ["--scene", self.scene, "--preflight-only"])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["preflight"], "OK")

    def test_opt_in_is_accepted_then_validates_input_offline(self):
        for root in ROOTS:
            for name, args in self.operations(missing=True):
                with self.subTest(root=root.parent.name, script=name):
                    result = self.invoke(root, name, [*args, "--standalone-session"])
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertIn("FileNotFoundError", result.stderr)
                    self.assertNotIn("OFFLINE_GUARD_SERVER_START", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
