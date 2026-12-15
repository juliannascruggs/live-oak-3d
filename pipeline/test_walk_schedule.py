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


def test_height_width_schedule_reads_all_printed_door_types():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((20, 30), 'DOOR SCHEDULE')
        for i, (tag, desc, width) in enumerate([
            ('P2', 'POCKET DOOR', "2' - 6\""), ('BC2', 'BYPASS CLOSET', "6' - 0\""),
            ('OG1', 'OVERHEAD GARAGE', "8' - 6\""), ('SL.1', '2 PANEL SLIDER', "15' - 6\"")
        ]):
            page.insert_text((20+135*i, 80), f"{tag}\n{desc}\n1\n8' - 0\"\n{width}")
        rows = garage_schedule(doc)
        assert [(r['tag'], r['kind'], r.get('style'), r['width']) for r in rows] == [
            ('P2', 'door', 'pocket', 2.5), ('BC2', 'door', 'bypass', 6),
            ('OG1', 'garage', None, 8.5), ('SL.1', 'door', 'slider', 15.5)]


def test_schedule_audit_keeps_repeated_marks_and_unresolved_geometry():
    from parse_plan_pdf import audit_door_marks

    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((95, 84), 'SW2', fontsize=5)
        page.insert_text((245, 84), 'SW2', fontsize=5)
        page.insert_text((150, 84), '7', fontsize=5)  # unboxed drawing note
        page.insert_text((180, 84), '7', fontsize=5)
        page.draw_circle((181.4,82),4)
        rows = audit_door_marks(page, 10,
            [dict(tag=tag, width=3, head=8, src='pdf:p2:door-schedule') for tag in ('SW2', '7')],
            [dict(id='a', a=[9,-9], b=[12,-9])],
            [dict(id='a1', wall='a', kind='opening', at=0, width=3,
                  src='pdf:p1:tag-SW2+jambs;pdf:p2:door-schedule')])
        assert [(r['tag'], r['opening']) for r in rows] == [('SW2', 'a1'), ('SW2', None), ('7', None)]
        assert [r['schedule'] for r in rows] == ['pdf:p2:door-schedule'] * 3


def test_painted_swing_requires_structural_junction_at_offset_tag():
    from parse_plan_pdf import segments, tagged_portals

    def matches(closed_end):
        with pymupdf.open() as doc:
            page = doc.new_page()
            page.insert_text((106, 87), 'SW2', fontsize=5)
            page.draw_rect((96,100.5,131,104.5), color=None, fill=(.5,.5,.5))
            for x in (100,124):
                page.draw_line((x,100),(x,105),width=.72)
            for y in (100,105):
                page.draw_line((124,y),(129,y),width=.72)
            page.draw_line((100,100),(96,100),width=.72)
            if closed_end:
                page.draw_line((96,105),(100,105),width=.72)
            page.draw_line((96,96),(96,114),width=.72)
            h,v,*_ = segments(page,9)
            return [gap for gap,_ in tagged_portals(page,h,v,9,[dict(tag='SW2',width=8/3,
                                                         schedule_layout='height-width')])]

    assert matches(True) == [(0,100,124,100,105)]
    assert not matches(False)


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
    # The mudroom/laundry wall has two 1.92-pt structural stubs at
    # one jamb, backed by 4.2-pt gray fill continuing through the cut.
    assert any('tag-SW1+jambs;pdf:p6:' in o['src'] and o['width'] == pytest.approx(3)
               for o in openings)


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
