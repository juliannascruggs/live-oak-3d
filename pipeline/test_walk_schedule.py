from pathlib import Path
import json

import pymupdf
import pytest

from parse_plan_pdf import garage_schedule, main


def test_alphanumeric_swing_schedule_preserves_height_width_order():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((20, 30), 'DOOR SCHEDULE')
        page.insert_text((20, 80), 'SW2\nSWING\n11\n8\' - 0"\n2\' - 8"')
        page.insert_text((150, 80), 'SW3\nSWING\n3\n8\' - 0"\n2\' - 4"')
        page.insert_text((280, 80), 'SW4\nSWING\n3\n2\' - 4"\n8\' - 0"')
        rows = garage_schedule(doc)
        assert [(r['tag'], r['head'], r['width']) for r in rows] == [
            ('SW2', 8, 2 + 8/12), ('SW3', 8, 2 + 4/12)]


def test_dimensional_plan_models_tagged_guest_suite_jambs(tmp_path):
    path = Path(__file__).parent/'inputs/1802-raleigh-ave/city/permit_plans.pdf'
    if not path.exists():
        pytest.skip('private fixture unavailable')
    main(path, tmp_path)
    floor = json.loads((tmp_path/'house.json').read_text())['floors'][0]
    openings = [o for o in floor['openings'] if o['kind'] == 'opening']
    walls = {w['id']: w for w in floor['walls']}
    spans = [(tuple(walls[o['wall']]['a']), tuple(walls[o['wall']]['b'])) for o in openings]
    assert len(spans) == len(set(spans))
    assert any('tag-SW2+jambs;pdf:p6:' in o['src'] and abs(o['width'] - 8/3) < .02
               for o in openings)
    # A different SW3 elsewhere is horizontal; the guest bath cut is vertical.
    assert any('tag-SW3+jambs;pdf:p6:' in o['src'] and abs(o['width'] - 21.12/9) < .02
               and abs(walls[o['wall']]['a'][0] - walls[o['wall']]['b'][0]) < .001
               for o in openings)
    assert any('tag-DS1+jambs' in o['src'] and abs(o['width'] - 13/3) < .02
               for o in floor['openings'])


def test_subthreshold_face_return_must_end_at_structural_t():
    from parse_plan_pdf import segments, tagged_portals

    def matches(terminate):
        with pymupdf.open() as doc:
            page = doc.new_page()
            page.insert_text((120, 116), 'SW3', fontsize=5)
            for y in (100, 121):
                page.draw_line((122,y),(126,y),width=.72)
            for x in (122,126):
                for a,b in ((98.08,100),(121,150)):
                    page.draw_line((x,a),(x,b),width=.72)
            if terminate:
                page.draw_line((105,98.08),(122,98.08),width=.72)
                page.draw_line((126,98.08),(145,98.08),width=.72)
            horizontal, vertical, *_ = segments(page, 9)
            return list(tagged_portals(page, horizontal, vertical, 9, [dict(
                tag='SW3', width=21/9, schedule_layout='height-width')]))

    assert not matches(False)
    assert [gap for gap, _ in matches(True)] == [(1,100,121,122,126)]
