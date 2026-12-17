"""Check garage evidence on all four local Austin permit Record Sets."""
from pathlib import Path

import pymupdf
import pytest

from parse_plan_pdf import garage_schedule, parse_sheet

HOUSES = Path(__file__).resolve().parents[1] / 'training' / 'houses'


@pytest.mark.parametrize('house,page,unit,width,head', [
    ('4513-hank-ave', 3, None, 291/18, 8),
    ('4407-merle-dr', 8, 'A', 16, None),
    ('4407-merle-dr', 10, 'B', 16, None),
    ('4700-banister-ln', 5, None, 8, 8),
    ('803-herndon-ln', 4, None, None, None),
])
def test_record_set_garage_bays(house, page, unit, width, head):
    paths = [p for p in (HOUSES/house/'plans').glob('*.pdf') if 'record set' in p.name.lower()]
    if not paths:
        pytest.skip('local Record Set absent')
    pdf, = paths
    with pymupdf.open(pdf) as doc:
        floor = parse_sheet(doc[page-1], page-1, 18, 0, garage_schedule(doc), unit=unit)
    bays = [o for o in floor['openings'] if o['kind'] == 'garage']
    if width is None:
        assert bays == []
        return
    bay, = bays
    assert bay['width'] == pytest.approx(width, abs=.01)
    assert bay['head'] == head
    w, = [w for w in floor['walls'] if w['id'] == bay['wall']]
    assert w['exterior']
    x = w['a'][0] + (bay['at'] + bay['width']/2 if house != '4700-banister-ln' else 0)
    assert x == pytest.approx({3: 1605.5, 8: 1174.57, 10: 532.04, 5: 1853.12}[page]/18, abs=.02)
