"""Offline regression: one task must not create multiple target decks."""
from pathlib import Path
import importlib.util,json,tempfile,unittest
root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('renderer_guard',root/'scripts/render_scene.py')
renderer=importlib.util.module_from_spec(spec);spec.loader.exec_module(renderer)

class TargetLock(unittest.TestCase):
    def test_second_target_rejected_and_original_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);scene=p/'scene.json';scene.write_text('{}')
            registry,record=renderer.lock_task_target(scene,p/'figure.pptx')
            with self.assertRaisesRegex(ValueError,'second deck'):
                renderer.lock_task_target(scene,p/'figure-v2.pptx')
            self.assertEqual(json.loads(registry.read_text())['target_pptx'],str(p/'figure.pptx'))

    def test_created_target_requires_in_place_edit(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);scene=p/'scene.json';scene.write_text('{}')
            registry,record=renderer.lock_task_target(scene,p/'figure.pptx')
            record['presentation_name']='test task';registry.write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError,'already created'):
                renderer.lock_task_target(scene,p/'figure.pptx')

    def test_reserved_but_not_created_target_can_retry(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);scene=p/'scene.json';scene.write_text('{}')
            a,_=renderer.lock_task_target(scene,p/'figure.pptx')
            b,_=renderer.lock_task_target(scene,p/'figure.pptx')
            self.assertEqual(a,b)

    def test_existing_user_file_is_never_rebuilt(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);scene=p/'scene.json';scene.write_text('{}')
            output=p/'figure.pptx';output.write_bytes(b'existing user file')
            with self.assertRaises(FileExistsError):renderer.lock_task_target(scene,output)
            self.assertEqual(output.read_bytes(),b'existing user file')

if __name__=='__main__':unittest.main()
