from pathlib import Path
import json
import pytest
from parse_plan_pdf import main

ROOT = Path(__file__).resolve().parents[1]


def test_lower_plan_builds_only_the_documented_bedroom_step_and_opens_porch(tmp_path):
    pdf = ROOT/'training/houses/803-herndon-ln/plans/803 HERNDON LN RECORD SET.pdf'
    if not pdf.exists():
        pytest.skip('private permit fixture unavailable')
    main(pdf,tmp_path)
    floor, upper = json.loads((tmp_path/'house.json').read_text())['floors']
    bedroom, = [r for r in floor['rooms'] if 'BED 1' in r['labels']]
    assert bedroom.get('floor_offset') == 1.5
    treads = floor['local_steps']
    assert [s['rise'] for s in treads if 'two-dn-treads' in s['src']] == [.5,1.,1.5]
    interior = [s for s in treads if ':interior-UP' in s['src']]
    assert [s['rise'] for s in interior[:2]] == [.5,1.]
    assert any(s['rise']==1.5 and s.get('threshold') for s in interior)
    bath, = [r for r in floor['rooms'] if 'BATH 1' in r['labels']]
    assert bath['floor_offset'] == 1.5
    assert not upper.get('stair_openings')  # not a Level 1–2 stair
    door, = [o for o in floor['openings'] if o.get('open_to') == 'PORCH']
    assert door['width'] == pytest.approx(3.0043, abs=.001)
    assert door['open_angle_deg'] == 90
    assert door['threshold_extension_ft'] > 0
    assert len(floor['labeled_spaces']) == len(floor['labels'])
    assert sum(s['room_id'] is None for s in floor['labeled_spaces']) == 2


def test_short_flight_rejected_without_its_direction_mark():
    import pymupdf
    from parse_plan_pdf import parse_sheet
    from permit_split_levels import compile_local_steps

    pdf = ROOT/'training/houses/803-herndon-ln/plans/803 HERNDON LN RECORD SET.pdf'
    if not pdf.exists():
        pytest.skip('private permit fixture unavailable')
    with pymupdf.open(pdf) as doc:
        floor = parse_sheet(doc[3], 3, 18, 0, [])
        page = doc[3]
        marks = [w for w in page.get_text('words') if w[4]=='DN' and w[0]<950]
        assert len(marks)==1
        page.add_redact_annot(pymupdf.Rect(marks[0][:4]),fill=False)
        page.apply_redactions(images=0,graphics=0)
        compile_local_steps(doc, floor)
        assert not floor.get('local_steps')
