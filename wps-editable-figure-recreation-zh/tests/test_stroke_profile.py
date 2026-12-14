"""Synthetic stroke diagnostics; no WPS/COM connection."""
from pathlib import Path
import importlib.util,tempfile,unittest
from PIL import Image,ImageDraw
p=Path(__file__).resolve().parents[1]/'scripts/measure_stroke_profile.py'
s=importlib.util.spec_from_file_location('strokes',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class StrokeProfile(unittest.TestCase):
    def test_period_mismatch_stable_across_thresholds(self):
        with tempfile.TemporaryDirectory()as td:
            d=Path(td)
            for name,period in(('a',6),('b',7)):
                im=Image.new('RGB',(240,20),'white');draw=ImageDraw.Draw(im)
                for x in range(5,235,period):draw.line((x,10,x+2,10),fill='black')
                im.save(d/(name+'.png'))
            r=m.compare(d/'a.png',d/'b.png',[3,7,237,14])
            for v in r['measurements']:
                self.assertEqual(v['reference']['median_period_px'],6)
                self.assertEqual(v['preview']['median_period_px'],7)
                self.assertEqual(v['period_delta_px'],1)
    def test_shifted_line_measured_without_false_rotation(self):
        with tempfile.TemporaryDirectory()as td:
            d=Path(td)
            for name,dy in(('a',0),('b',4)):
                im=Image.new('RGB',(180,70),'white');ImageDraw.Draw(im).line((10,20+dy,170,52+dy),fill='black',width=1);im.save(d/(name+'.png'))
            r=m.compare(d/'a.png',d/'b.png',[15,10,165,65])
            for v in r['measurements']:
                self.assertTrue(all(3.5<x<4.3 for x in v['line_normal_displacement_px']))
    def test_y_axis_on_white_stroke_dark_background(self):
        with tempfile.TemporaryDirectory()as td:
            d=Path(td)
            for name,dx in(('a',0),('b',3)):
                im=Image.new('RGB',(70,180),'black');ImageDraw.Draw(im).line((20+dx,10,20+dx,170),fill='white',width=1);im.save(d/(name+'.png'))
            r=m.compare(d/'a.png',d/'b.png',[10,15,35,165],axis='y')
            for v in r['measurements']:
                self.assertTrue(all(abs(x-3)<.01 for x in v['line_normal_displacement_px']))
    def test_empty_roi_has_no_false_fit(self):
        with tempfile.TemporaryDirectory()as td:
            p=Path(td)/'a.png';Image.new('RGB',(50,20),'white').save(p)
            r=m.compare(p,p,[0,0,50,20])
            for v in r['measurements']:self.assertNotIn('line_fit',v['reference'])
if __name__=='__main__':unittest.main()
