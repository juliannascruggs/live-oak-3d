from pathlib import Path
import json
import pytest

from parse_plan_pdf import main
from roof_compile import compile_permit_roof

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'training/houses/803-herndon-ln/plans/803 HERNDON LN RECORD SET.pdf'


def test_herndon_installs_distinct_permit_roof_tiers(tmp_path):
    if not PDF.exists():
        pytest.skip('private record set unavailable')
    main(PDF, tmp_path)
    house = json.loads((tmp_path/'house.json').read_text())
    roof = compile_permit_roof(PDF, house)
    assert not roof['errors'], roof['errors']
    assert not roof['audit']['uncovered_room_sqft'][1]
    assert len(roof['audit']['assemblies']) == 4
    assert sum(f.get('material') == 'glass' for f in roof['facets']) == 4
    assert max(p[2] for f in roof['facets'] for p in f['vertices']) == pytest.approx(25.71, abs=.25)
    assert {f['wall_level'] for f in roof['facets']} == {0, 1}
    assert any(w['name'] == 'Roof tier wall' for w in roof['walls'])
    assert any(w['name'] == 'Upper wall to roof' for w in roof['walls'])

    from roof_compile import place_roof
    band, = roof['story_bands']
    assert band['top'] == house['floors'][1]['z']
    assert band['bottom'] == house['floors'][0]['z'] + house['floors'][0]['ceiling']
    assert band['sections'][0]['holes'], 'registered stair cut must remain open'
    moved, = place_roof(roof,lambda p:(p[0]+3,p[1]-4),2)['story_bands']
    assert moved['top'] == band['top']+2
    x,y = band['sections'][0]['holes'][0][0]
    assert moved['sections'][0]['holes'][0][0] == (x+3,y-4)
    assert 'area diagram path 1632' in band['wall_envelope']['src']
    assert moved['wall_envelope']['poly'] == [(x+3,y-4) for x,y in band['wall_envelope']['poly']]
    ridge = roof['audit']['ridge_decision']
    assert ridge['architectural_relative_ft'] == pytest.approx(25 + 7.625/12)
    assert ridge['pitch_profile_residual_in'] < 1
    assert ridge['tent_label_conflict_in'] == pytest.approx(8.625)
    assert not ridge['field_verified']

    carport, = roof.get('exterior_slabs', [])
    assert carport['name'] == 'Carport slab'
    assert carport['top'] == pytest.approx(-1.375/12)
    from shapely.geometry import Polygon
    assert Polygon(carport['poly']).area == pytest.approx(396.04, abs=.1)
    assert 'p4' in carport['src']
    posts = [m for m in roof['members'] if m['name']=='Carport post']
    assert len(posts)==4
    from shapely.geometry import Point
    from permit_roof import plane, height
    for post in posts:
        a,b,c,d = post['vertices']
        center = tuple((u+v)/2 for u,v in zip(a[:2],b[:2]))
        assert post['width'] == pytest.approx(5.24/18, abs=.003)
        assert a[2] == b[2] == carport['top']
        cover = [f for f in roof['facets'] if Polygon([p[:2] for p in f['vertices']]).covers(Point(center))]
        assert c[2] == pytest.approx(height(plane(cover[0]['vertices']), b[:2]))
        assert d[2] == pytest.approx(height(plane(cover[0]['vertices']), a[:2]))

    assert roof.get('envelopes'), 'require registered wall containment'
    assert any(r['name']=='Permit fascia' for r in roof['walls'])
    assert any(r['name']=='Permit soffit' for r in roof['details'])
    from shapely.geometry import shape
    from roof_wall_clip import clip_story_walls
    upper = house['floors'][1]
    skins = [r for r in roof['facets'] if r['wall_level']==1]
    envelope = shape(roof['envelopes'][1])
    x0, y0, _, _ = envelope.bounds
    fake = dict(id='detached-control', a=(x0-2,y0), b=(x0-2,y0+3), t=.5,
                exterior=True, src='fixture: stray exterior post')
    upper['walls'].append(fake)
    clip_story_walls(upper, skins, envelope, contain_exterior=True)
    assert fake['roof_clip']==[]
    assert any(w.get('roof_clip') != [] for w in upper['walls'] if w.get('exterior'))
    from stepped_permit_roof import choose_ridge
    with pytest.raises(ValueError,match='not corroborated'):
        choose_ridge(24+11/12, 628+7.625/12, 627+11/12, 603)

    # A changed crest pick must abort the assembly, not silently shift its eave.
    import pymupdf
    from stepped_permit_roof import (compile_stepped, HERNDON_TIERS,
                                     HERNDON_UNMARKED, HERNDON_PLANE_STATIONS)
    level, paths, page, datum, eave, crest = HERNDON_TIERS[0]
    wrong = ((level, paths, page, datum, eave, crest+9), *HERNDON_TIERS[1:])
    with pymupdf.open(PDF) as doc, pytest.raises(ValueError, match='misses elevation peak'):
        compile_stepped(doc, house, tiers=wrong, unmarked=HERNDON_UNMARKED,
                        roof_page=6, floor_page=5, plane_stations=HERNDON_PLANE_STATIONS)
