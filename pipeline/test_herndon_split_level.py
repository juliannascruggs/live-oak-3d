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
    approach = [s for s in treads if 'two-dn-treads' in s['src']]
    assert [s['rise'] for s in approach] == [.5,1.,1.5]
    assert [s['exterior_support']['kind'] for s in approach[:2]] == ['exterior-step']*2
    assert all('nosings' in s['exterior_support']['src'] for s in approach[:2])
    assert 'exterior_support' not in approach[-1]  # jamb threshold remains in the wall
    interior = [s for s in treads if ':interior-UP' in s['src']]
    assert [s['rise'] for s in interior[:2]] == [.5,1.]
    assert any(s['rise']==1.5 and s.get('threshold') for s in interior)
    bath, = [r for r in floor['rooms'] if 'BATH 1' in r['labels']]
    assert bath['floor_offset'] == 1.5
    # Local raised treads and the separately registered story stair coexist.
    story, = floor['stairs']
    assert (story['risers'], story['base_offset'], story['up_to']) == (16, 1.5, 1)
    assert story['riser_inches'] == pytest.approx(7)
    assert floor['z'] + story['base_offset'] + story['rise_inches']/12 == pytest.approx(upper['z'], abs=.001)
    opening, = upper['stair_openings']
    assert opening['src'] == story['src']
    assert ':interior-UP' not in opening['src']
    door, = [o for o in floor['openings'] if o.get('open_to') == 'PORCH']
    assert door['width'] == pytest.approx(3.0043, abs=.001)
    assert door['open_angle_deg'] == 90
    assert door['threshold_extension_ft'] > 0
    assert len(floor['labeled_spaces']) == len(floor['labels'])
    assert all(s['room_id'] for s in floor['labeled_spaces'])
    assert len({s['room_id'] for s in floor['labeled_spaces'] if s['text']=='DECK'}) == 2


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
