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
    assert {row['kind']: row['written_sqft'] for row in areas if row['kind'] != 'covered_porch'} == {
        'conditioned': 1632, 'garage': 230, 'uncovered_patio': 194,
    }
    assert sorted(r['written_sqft'] for r in areas if r['kind']=='covered_porch') == [285,349]
    assert sum(r['written_sqft'] for r in areas if r['kind'] in ('conditioned','garage')) == 1862
    assert max(abs(r['written_sqft']-r['measured_sqft']) for r in areas) < 2


@pytest.mark.parametrize(('address', 'facets', 'partial'), [
    ('4513-hank-ave', 9, True), ('4700-banister-ln', 21, False),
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
