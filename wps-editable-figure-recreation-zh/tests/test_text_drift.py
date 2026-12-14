"""Offline drift diagnostic tests with known raster displacement."""
from pathlib import Path
import importlib.util,tempfile,unittest
from PIL import Image,ImageDraw
p=Path(__file__).resolve().parents[1]/'scripts/measure_text_drift.py'
s=importlib.util.spec_from_file_location('drift_diagnostic',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)

class TextDrift(unittest.TestCase):
    def fixture(self,d,name,positions,light=False):
        im=Image.new('RGB',(180,50),'black'if light else'white')
        draw=ImageDraw.Draw(im)
        for x in positions:draw.rectangle((x,15,x+5,30),fill='white'if light else'black')
        path=d/(name+'.png');im.save(path);return path
    def test_equal_image_zero_drift(self):
        with tempfile.TemporaryDirectory()as td:
            d=Path(td);a=self.fixture(d,'a',[10,30,50,70]);r=m.compare(a,a,[0,0,180,50])
            self.assertEqual(r['max_absolute_centroid_dx_px'],0)
    def test_cumulative_drift_is_detected(self):
        with tempfile.TemporaryDirectory()as td:
            d=Path(td);a=self.fixture(d,'a',[10,30,50,70]);b=self.fixture(d,'b',[10,31,52,73]);r=m.compare(a,b,[0,0,180,50])
            self.assertEqual(r['status'],'MEASURED_DRIFT_REVIEW')
            self.assertAlmostEqual(r['drift_px_per_run'],1)
            self.assertAlmostEqual(r['max_absolute_centroid_dx_px'],3)
    def test_anchor_shift_is_not_spacing_drift(self):
        with tempfile.TemporaryDirectory()as td:
            d=Path(td);a=self.fixture(d,'a',[10,30,50,70]);b=self.fixture(d,'b',[13,33,53,73]);r=m.compare(a,b,[0,0,180,50])
            self.assertAlmostEqual(r['anchor_offset_px'],3)
            self.assertAlmostEqual(r['drift_px_per_run'],0)
    def test_count_mismatch_requires_review(self):
        with tempfile.TemporaryDirectory()as td:
            d=Path(td);a=self.fixture(d,'a',[10,30,50,70]);b=self.fixture(d,'b',[10,30,50]);r=m.compare(a,b,[0,0,180,50])
            self.assertEqual(r['status'],'NEEDS_CORRESPONDENCE_REVIEW')
    def test_white_on_dark_works(self):
        with tempfile.TemporaryDirectory()as td:
            d=Path(td);a=self.fixture(d,'a',[10,30,50,70],True);b=self.fixture(d,'b',[10,31,52,73],True);r=m.compare(a,b,[0,0,180,50])
            self.assertEqual(r['status'],'MEASURED_DRIFT_REVIEW')
if __name__=='__main__':unittest.main()
