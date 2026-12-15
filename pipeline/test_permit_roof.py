from copy import deepcopy
from pathlib import Path

import pytest

import permit_roof as roof

ROOT = Path(__file__).resolve().parents[1]


def sample():
    return dict(
        footprint=[(0, 0), (8, 0), (8, 6), (0, 6)],
        facets=[dict(vertices=[(0, 0, 10), (8, 0, 10), (8, 3, 13), (0, 3, 13)], pitch=1, src='roof A'),
                dict(vertices=[(0, 3, 13), (8, 3, 13), (8, 6, 10), (0, 6, 10)], pitch=1, src='roof A')],
        walls=[dict(vertices=[(0, 0, 10), (0, 3, 10), (0, 3, 13)], src='elevation B')],
        ridge_controls=[(0, 3, 13), (8, 3, 13)],
    )


def test_closed_source_shell():
    assert not roof.check_shell(**sample())


@pytest.mark.parametrize(('defect', 'reason'), [
    ('missing', 'coverage'), ('ridge_gap', 'seam'), ('wall_gap', 'wall contact'),
    ('poke', 'wall contact'), ('wrong_ridge', 'ridge control'), ('overlap', 'overlap'),
    ('jagged', 'nonplanar'), ('floating', 'coverage'),
])
def test_deliberate_bad_shell(defect, reason):
    data = deepcopy(sample())
    first, second = data['facets']
    if defect == 'missing':
        data['facets'].pop()
    elif defect == 'ridge_gap':
        second['vertices'] = [(x,y,z+.3) for x,y,z in second['vertices']]
    elif defect in ('poke', 'wall_gap'):
        data['walls'][0]['vertices'][-1] = (0,3,13+(.25 if defect=='poke' else -.25))
    elif defect == 'wrong_ridge':
        data['ridge_controls'][0] = (0,3,13.35)
    elif defect == 'overlap':
        data['facets'].append(first)
    elif defect == 'jagged':
        second['vertices'][-1] = (0,6,10.2)
    elif defect == 'floating':
        data['facets'].append(dict(vertices=[(9,0,10),(10,0,11),(10,1,11),(9,1,10)],pitch=1,src='roof A'))
    assert any(reason in error for error in roof.check_shell(**data))


def test_existing_wall_above_roof_is_not_a_valid_contact():
    from roof_compile import wall_poke_checks

    walls = [dict(id='gable', a=(0,0), b=(0,3), exterior=True)]
    floors = [dict(z=0, ceiling=10, walls=walls)]
    assert not wall_poke_checks(sample()['facets'], [0,0], floors)
    floors[0]['ceiling'] += .25
    assert wall_poke_checks(sample()['facets'], [0,0], floors) == [
        'gable: wall top above roof by 3.0 in',
    ]


def test_banister_area_diagram_is_not_site_coverage():
    import pymupdf
    file = ROOT/'training/houses/4700-banister-ln/plans/RECORD SET.pdf'
    if not file.exists():
        pytest.skip('private permit input absent')
    with pymupdf.open(file) as pages:
        areas = roof.area_diagram(pages[2], 4.5)
    assert {row['kind']: row['written_sqft'] for row in areas if row['kind'] not in ('covered_porch', 'upper_conditioned', 'balcony')} == {
        'conditioned': 1632, 'garage': 230, 'uncovered_patio': 194,
    }
    assert sorted(r['written_sqft'] for r in areas if r['kind']=='covered_porch') == [285,349]
    assert sum(r['written_sqft'] for r in areas if r['kind'] in ('conditioned','garage')) == 1862
    assert max(abs(r['written_sqft']-r['measured_sqft']) for r in areas if r['kind']!='balcony') < 2
    assert next(r for r in areas if r['kind']=='upper_conditioned')['measured_sqft'] == pytest.approx(1446.36, abs=.02)


@pytest.mark.parametrize(('address', 'facets', 'partial'), [
    ('4513-hank-ave', 23, True), ('4700-banister-ln', 21, False),
])
def test_record_set_roof_build(address, facets, partial):
    import json
    from roof_compile import compile_permit_roof

    city = ROOT/'build/scenes'/address/'city'
    pdf, model = city/'permit_plans.pdf', city/'house.json'
    if not (pdf.exists() and model.exists()):
        pytest.skip('private cached scene input absent')
    result = compile_permit_roof(pdf, json.loads(model.read_text()))
    assert result is not None
    assert not result['errors']
    assert len(result['facets']) == facets and result['walls']
    assert bool(result['limitations']) == partial


def test_hank_side_projection_covers_the_a6_jog():
    import json
    from shapely.geometry import Polygon, Point
    import pymupdf
    from roof_compile import compile_permit_roof, sheet_origin
    from roof_record_sets import HANK_LAYOUT
    city = ROOT/'build/scenes/4513-hank-ave/city'
    pdf, model = city/'permit_plans.pdf', city/'house.json'
    if not (pdf.exists() and model.exists()):
        pytest.skip('private cached scene input absent')
    house = json.loads(model.read_text())
    result = compile_permit_roof(pdf, house)
    with pymupdf.open(pdf) as doc:
        x,y = sheet_origin(doc, HANK_LAYOUT, house['floors'][0])
    pick = Point((1309-x)/18,(y-1120)/18)
    project = [f for f in result['facets'] if Polygon([v[:2] for v in f['vertices']]).covers(pick)]
    assert [f['name'] for f in project]==['Side eave projection']
    assert min(v[2] for v in project[0]['vertices'])==pytest.approx(house['floors'][1]['z']+(1186.90-958.38)/18,abs=.001)
    returns = [w for w in result['walls'] if w['name']=='Side eave return']
    assert returns
    stations = [tuple(sorted(tuple(v[:2]) for v in w['vertices'][:2])) for w in returns]
    assert len(stations) == len(set(stations)), 'no coplanar duplicate returns along a shared roof step'
    eq = roof.plane(project[0]['vertices'])
    assert all(abs(z + project[0]['thickness'] - roof.height(eq,(x,y))) < .001
               for w in returns for x,y,z in w['vertices'][2:])


def test_hank_cricket_has_continuous_valley_and_separate_balcony():
    import json
    from roof_compile import compile_permit_roof
    city = ROOT/'build/scenes/4513-hank-ave/city'
    pdf, model = city/'permit_plans.pdf', city/'house.json'
    if not (pdf.exists() and model.exists()):
        pytest.skip('private cached scene input absent')
    result = compile_permit_roof(pdf, json.loads(model.read_text()))
    cricket, = [f for f in result['facets'] if f['name']=='Balcony cricket']
    parent, = [f for f in result['facets'] if f['name']=='master gable west']
    assert cricket['pitch'] == pytest.approx(.25, abs=.01)
    first, last = cricket['vertices'][0], cricket['vertices'][-1]
    eq = roof.plane(parent['vertices'])
    assert all(abs(z-roof.height(eq,(x,y)))<.001 for x,y,z in (first,last))
    assert cricket['vertices'][1][0] == pytest.approx(first[0])


def test_hank_three_documented_shed_dormers():
    import json
    from roof_compile import compile_permit_roof
    city = ROOT/'build/scenes/4513-hank-ave/city'
    pdf, model = city/'permit_plans.pdf', city/'house.json'
    if not (pdf.exists() and model.exists()):
        pytest.skip('private cached scene input absent')
    result = compile_permit_roof(pdf, json.loads(model.read_text()))
    dormers = [f for f in result['facets'] if f['name'].startswith('Shed dormer ')]
    assert len(dormers) == 3
    for f in dormers:
        assert f['pitch'] == pytest.approx(1/3)
        assert min(z for _,_,z in f['vertices']) == pytest.approx((691.76-332.94)/18, abs=.01)
    assert len([w for w in result['walls'] if w['name'].startswith('Dormer cheek')]) == 6
    assert sorted(round(f['pitch'],3) for f in result['facets'] if 'lower canopy' in f['name']) == [.667]*3


def test_saved_hank_room_roof_coverage_excludes_only_the_open_balcony():
    import json
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    house = json.loads((ROOT/'app/data/scenes/4513-hank-ave/house.json').read_text())
    def uncovered(facets):
        shell = unary_union([Polygon([v[:2] for v in f['vertices']]) for f in facets])
        return {r['name']:Polygon(r['poly'],r.get('holes',[])).difference(shell).area
                for fl in house['floors'] for r in fl['rooms']
                if Polygon(r['poly'],r.get('holes',[])).difference(shell).area > .01}
    facets = house['roof_facets']
    assert set(uncovered(facets)) == {'Balcony'}
    removed = [f for f in facets if f['name']!='Side eave projection']
    assert set(uncovered(removed))-{'Balcony'}, 'must catch a missing roof over a room'


def test_detached_roof_fragment_uses_spatial_contact_not_area_threshold():
    data = sample()
    from permit_roof import roof_fragments
    assert roof_fragments(data['facets']) == []
    fragment = deepcopy(data['facets'][1])
    fragment['vertices'] = [(x,y,z+.25) for x,y,z in fragment['vertices']]
    fragment['name'] = 'lifted strip'
    assert roof_fragments([*data['facets'],fragment]) == ['lifted strip: detached roof facet']
    # A small assembly can be internally joined and still float as a unit.
    clone = deepcopy(data['facets'])
    for i, facet in enumerate(clone):
        facet['name'] = f'floating assembly {i}'
        facet['vertices'] = [(x+20,y,z+.25) for x,y,z in facet['vertices']]
    assert roof_fragments([*data['facets'], *clone]) == [
        'floating assembly 0: detached roof facet', 'floating assembly 1: detached roof facet',
    ]
