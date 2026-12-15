import json
from pathlib import Path

from shapely.geometry import Polygon
from shapely.ops import unary_union

from permit_eaves import finish_eaves
from roof_seam_finish import seam_infill

SCENES = Path(__file__).resolve().parents[1] / 'app/data/scenes'


def house(address):
    return json.loads((SCENES / address / 'house.json').read_text())


def footprint(facets):
    return unary_union([Polygon([v[:2] for v in row['vertices']]) for row in facets])


def test_one_fascia_per_exposed_edge_even_if_a_facet_is_repeated():
    facet = dict(name='flat', vertices=[(0,0,8), (8,0,8), (8,6,8), (0,6,8)],
                 src='fixture: roof plan', wall_level=0)
    fascia, _ = finish_eaves([facet, facet, facet], {0: footprint([facet])}, .4, 'fixture: eave section')
    assert len(fascia) == 4


def test_banister_saved_fascia_has_one_owner_per_edge():
    fascia = [w for w in house('4700-banister-ln')['roof_walls'] if w['name'] == 'Permit fascia']
    assert len(fascia) == len({tuple(sorted(map(tuple, f['vertices']))) for f in fascia}) == 18


def test_herndon_skin_closes_internal_drafting_cracks_without_moving_source_facets():
    roof = house('803-herndon-ln')['roof_facets']
    intact = footprint(roof)
    assert sum(Polygon(r).area for r in intact.interiors) < 1e-8
    stripped = footprint([f for f in roof if f['name'] != 'Roof seam infill'])
    assert sum(Polygon(r).area for r in stripped.interiors) > .009  # negative control
    assert intact.exterior.equals(stripped.exterior)
    assert sum(f.get('material') == 'glass' for f in roof) == 4


def test_seam_finisher_preserves_real_openings_and_exterior_notches():
    def facet(x0, y0, x1, y1):
        return dict(vertices=[(x0,y0,8), (x1,y0,8), (x1,y1,8), (x0,y1,8)],
                    src='fixture: roof plan', wall_level=0)
    for width, expected in [(.01, True), (1, False)]:
        rows = [facet(0,0,4,1), facet(0,3,4,4), facet(0,1,2,3), facet(2+width,1,4,3)]
        assert bool(seam_infill(rows)) == expected
        assert not seam_infill(rows[1:])  # gap opens to the exterior
        rows[-1]['material'] = 'glass'
        assert not seam_infill(rows)
