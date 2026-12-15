"""Same-hash private replay through the actual address placement entry point."""
import json
from pathlib import Path
import shutil

import pytest

from scene_pipeline import run_placement


def test_checked_setback_reaches_private_numbered_stack_without_sheet_overrides(tmp_path):
    root = Path(__file__).resolve().parents[1]
    name = '8510-basil-hayden-ln'
    seed = root/'build/cold-address-setback-paired'/name
    if not (seed/'site-plan.json').is_file():
        pytest.skip('Private City evidence unavailable')
    out = tmp_path/name
    out.mkdir()
    for filename in ('topo.json', 'site-plan.json'):
        shutil.copyfile(seed/filename, out/filename)
    result = run_placement(name.replace('-', ' '), root=tmp_path)
    assert result['status'] == 'preview', result['reason']
    assert result['checks']['floor_to_slab']['held_out_overall_max_in'] < .3
    assert not result['checks']['terrain_grade']['datum_verified']
    assert result['checks']['sheet_selection'] == dict(floors=[7, 9], stair_notes=[6, 8], elevations=[3, 4, 5])
    assert (out/'editor/house.json').is_file()
    house = json.loads((out/'editor/house.json').read_text())
    lower, upper = house['floors']
    assert lower['stairs'][0]['risers'] == 16
    bay, = (o for o in lower['openings'] if o['kind'] == 'garage')
    assert 16 <= bay['width'] < 16.35
    assert bay['head'] == 7 and 'sectional' in bay['src']
    assert sum(l['text'] == 'PRIMARY BATH' for l in lower['labeled_spaces']) == 1
    assert sum(l['text'] == 'BATH' for l in lower['labeled_spaces']) == 1
    assert any('tag-40/80+jambs' in o['src'] for o in lower['openings'])
    assert any('tag-30/80+jambs' in o['src'] for o in upper['openings'])
    assert any('opposed-faceted-swings' in o['src'] for o in lower['openings'])
    assert all(any(o.get('door_style') == 'pocket' and 'inline-recessed-pocket' in o['src']
                   for o in f['openings']) for f in (lower, upper))
    from math import dist
    from shapely.geometry import Polygon
    void, = upper['open_to_below']
    assert 15 < dist(*void['edge']) < 16
    assert [label['text'] for label in upper['nonwalkable_labels']] == ['FAMILY ROOM']
    shape = Polygon(void['poly'])
    for f, key in ((upper, 'rooms'), (upper, 'uncounted_floor_faces'),
                   (upper, 'preview_slab_faces'), (lower, 'preview_cap_faces')):
        assert all(Polygon(face['poly'], face.get('holes', [])).intersection(shape).area < .03
                   for face in f[key])


def test_cached_mixed_site_keeps_the_front_porch_target(tmp_path):
    root = Path(__file__).resolve().parents[1]
    name = '1703-pasadena-dr'
    seed = root/'build/pasadena-dbl-cold'/name
    if not (seed/'site-plan.json').is_file():
        pytest.skip('Private City evidence unavailable')
    out = tmp_path/name
    out.mkdir()
    shutil.copyfile(seed/'topo.json', out/'topo.json')
    site = json.loads((seed/'site-plan.json').read_text())
    # Reproduce the older cached mixed-footprint schema used by replay.
    site['structures'][0].pop('porch_footprints')
    (out/'site-plan.json').write_text(json.dumps(site))
    result = run_placement(name.replace('-', ' '), root=tmp_path)
    assert result['status'] == 'preview', result['reason']
    lower = json.loads((out/'editor/house.json').read_text())['floors'][0]
    porch, = (r for r in lower['rooms'] if r['name'] == 'porch')
    assert porch['area_sf'] == pytest.approx(58.25, abs=.1)
    anchor, = (l for l in lower['labeled_spaces'] if l['text'] == 'FRONT PORCH')
    assert anchor['room_id'] == porch['id'] and anchor['status'] == 'assigned'


def test_sectional_tag_requires_two_structural_jambs_and_inset_leaf():
    import pymupdf
    from sectional_garage import sectional_bays

    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((180, 100), '160/70', fontsize=5)
        page.insert_text((176, 105), 'SECTIONAL', fontsize=5)
        caps = [(120, 89, 93, .48), (264, 89, 93, .48)]
        returns = [(y, a, b, .48) for y in (89, 93) for a,b in ((112,120),(264,273))]
        leaf = (87.5, 120, 264, .24)
        assert len(list(sectional_bays(page, returns+[leaf], caps, 9))) == 1
        assert not list(sectional_bays(page, returns+[leaf], caps[:1], 9))
        assert not list(sectional_bays(page, returns, caps, 9))


def test_inline_size_cannot_open_an_unwitnessed_wall():
    import pymupdf
    from witnessed_stack import slash_plan_portals

    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((17, 103), '40/80', fontsize=5)
        walls = [(99, -50, 10, .36), (103, -50, 10, .36),
                 (99, 46, 100, .36), (103, 46, 100, .36)]
        caps = [(10, 99, 103, .36), (46, 99, 103, .36)]
        assert len(list(slash_plan_portals(page, walls, caps, 9))) == 1
        assert not list(slash_plan_portals(page, walls, caps[:1], 9))
        assert not list(slash_plan_portals(page, walls + [(101, 10, 46, .24)], caps, 9))
