import json
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon

from parse_plan_pdf import main

ROOT = Path(__file__).resolve().parents[1]


def load_model(path, out, **kwargs):
    if not path.exists():
        pytest.skip('private permit fixture unavailable')
    main(path, out, **kwargs)
    return json.loads((out / 'house.json').read_text())


def test_glazed_swing_keeps_thick_wall_rough_jambs(tmp_path):
    floor = load_model(ROOT / 'pipeline/inputs/1802-raleigh-ave/city/permit_plans.pdf', tmp_path)['floors'][0]
    opening, = [o for o in floor['openings'] if 'tag-GS1+jambs' in o['src']]
    wall, = [w for w in floor['walls'] if w['id'] == opening['wall']]
    assert opening['door_style'] == 'glass-swing'
    assert opening['width'] == pytest.approx(3)
    assert wall['t'] == pytest.approx(8.76 / 9)
    assert wall['a'][0] == wall['b'][0]


def test_t_jamb_pocket_uses_structural_span_not_leaf_tip(tmp_path):
    f = load_model(ROOT / 'pipeline/inputs/1802-raleigh-ave/city/permit_plans.pdf', tmp_path)['floors'][0]
    o, = [o for o in f['openings'] if 'tag-P1+jambs' in o['src']]
    assert o['door_style'] == 'pocket'
    assert o['width'] == pytest.approx((365.88 - 338.76)/9, abs=.002)
    w, = [w for w in f['walls'] if w['id'] == o['wall']]
    assert w['a'][0] == w['b'][0] == pytest.approx(32.585, abs=.1)
    # The dimension's text mask crosses the opening, but isn't a wall.
    assert 'w0_121' in f['dimension_walls_rejected']


@pytest.mark.parametrize('missing', ['cheek', 'leaf', 'return'])
def test_split_pocket_rejects_missing_independent_ink(missing):
    import pymupdf
    from parse_plan_pdf import garage_schedule, split_pocket_portals

    path = ROOT / 'pipeline/inputs/1802-raleigh-ave/city/permit_plans.pdf'
    if not path.exists():
        pytest.skip('private permit fixture unavailable')
    with pymupdf.open(path) as doc:
        source = doc[7]
        schedule = garage_schedule(doc)
        assert {e['tag'] for _, e in split_pocket_portals(source, 9, schedule)} == {'P1'}
        class MissingInk:
            get_text = source.get_text

            def get_drawings(self):
                sequence = {'cheek': 1891, 'leaf': 14410, 'return': 4732}[missing]
                return [d for d in source.get_drawings() if d['seqno'] != sequence]

        assert not list(split_pocket_portals(MissingInk(), 9, schedule))


def test_painted_laundry_swing_uses_structural_caps_not_leaf_ends(tmp_path):
    path = ROOT / 'training/houses/4513-hank-ave/plans/Record Set.pdf'
    f = load_model(path, tmp_path, datum_pages=(5, 6, 7))['floors'][0]
    walls = {w['id']: w for w in f['walls']}
    o, = [o for o in f['openings'] if 'tag-2880+jambs' in o['src']
          and abs(walls[o['wall']]['a'][0] - 55.2) < .12]
    assert o['width'] == pytest.approx(51 / 18, abs=.003)
    assert any('LDRY' in r['labels'] for r in f['rooms'])


@pytest.mark.parametrize('missing', [None, 'cap', 'arc'])
def test_painted_swing_abstains_without_caps_and_swing(missing):
    import pymupdf
    from parse_plan_pdf import painted_swing_portals

    with pymupdf.open() as doc:
        page = doc.new_page()
        page.draw_rect((80,100,100,105.25), color=None, fill=(.5,)*3)
        if missing != 'cap':
            page.draw_rect((151,100,180,105.25), color=None, fill=(.5,)*3)
        page.draw_rect((100,100,151,106), color=None, fill=(1,)*3)
        if missing != 'arc':
            page.draw_bezier((151,106),(151,132),(130,154),(102.5,154))
        page.insert_text((110,98),'2880',fontsize=6)
        matches = list(painted_swing_portals(page,18,[dict(tag='2880', width=8/3,
                        src='pdf:p1:door-callout')]))
    assert [gap for gap, _ in matches] == ([(0,100,151,100,105.25)] if missing is None else [])


def test_unit_kitchen_is_not_sealed_by_dimension_pair(tmp_path):
    path = ROOT / 'training/houses/4407-merle-dr/plans/4407 MERLE DR- RECORD SET.pdf'
    f = load_model(path, tmp_path, unit='B')['floors'][0]
    label, = [l for l in f['labels'] if l['text'] == 'KITCHEN']
    assert any('KITCHEN' in r['labels'] and Polygon(r['poly']).covers(Point(label['at'])) for r in f['rooms'])
    # The dimension baseline and light cabinet/plan edge are not wall faces.
    assert not any(abs(w['a'][1] - 38.191) < .02 and abs(w['b'][1] - 38.191) < .02
                   and w['a'][0] < 44 < w['b'][0] for w in f['walls'])
