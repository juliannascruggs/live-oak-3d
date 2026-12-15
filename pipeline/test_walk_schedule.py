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
    assert any('tag-DS1+jambs' in o['src'] and abs(o['width'] - 13/3) < .02
               for o in floor['openings'])
