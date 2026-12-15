import shutil
import tempfile
import unittest
from pathlib import Path

import pymupdf

from round import build, challenge, sha


@unittest.skipUnless(shutil.which('tesseract'), 'Tesseract required for scan round trip')
class RasterTests(unittest.TestCase):
    def test_image_only_sheet_yields_local_evidence_but_no_metric_pass(self):
        with tempfile.TemporaryDirectory() as d, pymupdf.open() as vector, pymupdf.open() as scan:
            root = Path(d)
            p = vector.new_page(width=600, height=480)
            p.draw_rect(pymupdf.Rect(110, 130, 450, 360), width=3)
            p.insert_text((180, 230), 'BEDROOM', fontsize=16)
            q = scan.new_page(width=600, height=480)
            q.insert_image(q.rect, pixmap=p.get_pixmap(dpi=144))
            self.assertFalse(q.get_text().strip())
            pdf = root/'scan.pdf'
            scan.save(pdf)
            row = dict(path=str(pdf), sha256=sha(pdf), pages=[dict(page=1, kind='floor_plan', method='ocr', vector=False)])
            result = build(row, root/'out')
            checks, evidence = challenge(row, result, root/'out')
            self.assertEqual(checks['geometry'], 'UNKNOWN')
            self.assertEqual(evidence['raster_evidence_checks']['1'], {
                'label_read':'PASS', 'label_ink_association':'PASS', 'metric_scale':'UNKNOWN'})
            s = evidence['raster'][0]
            self.assertTrue((root/'out'/s['overlay']).is_file())
            self.assertTrue(any(l['text']=='BEDROOM' and l['candidate_cell'] for l in s['labels']))
