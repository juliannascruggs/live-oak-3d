import pytest
from shapely.geometry import Polygon

from projected_roof_tiers import register_profiles


def test_profile_translation_needs_a_distinct_held_out_station():
    # Three distinct slopes at known eave/crest spans; repeated profiles of
    # only the fit spans cannot substitute for the third drawing control.
    cells = [(Polygon([(x,0),(x+w,w),(x+w,w+3),(x,3)]), [((g,0),i)])
             for i,(x,w,g) in enumerate([(0,5,.25),(7,8,.5),(19,11,.75)])]
    sides = [(100,105,10,11.25),(107,115,12,16),(119,130,9,17.25)]
    shift, audit = register_profiles(cells, 0, sides, sign=1)
    assert shift == pytest.approx(-100)
    assert audit == {'fit_stations': 2, 'held_out_stations': 1}
    with pytest.raises(ValueError):
        register_profiles(cells, 0, sides[:2]*3, sign=1)
    with pytest.raises(ValueError):
        register_profiles(cells, 0, sides[:2]+[(120,131,9,17.25)], sign=1)


def test_two_view_elevation_sheet_recovers_lower_candidates_without_installing_them():
    from pathlib import Path
    import pymupdf
    from auto_permit_roof import arrow_controls, text_rows
    from projected_roof_tiers import projection_preview

    pdf = Path(__file__).resolve().parents[1] / 'build/cold-address-final/1703-pasadena-dr/city/permit_plans.pdf'
    if not pdf.exists():
        pytest.skip('Private permit replay input not available')
    with pymupdf.open(pdf) as doc:
        page = doc[3]
        ink = page.get_drawings()
        result = projection_preview(doc, 4, ink, arrow_controls(ink, list(text_rows(page)),18), 18)
    assert {r['view'] for r in result['registrations']} >= {'EAST','WEST'}
    assert all(r['held_out_stations'] > 0 for r in result['registrations'])
    assert len([f for f in result['projected_faces'] if max(v[2] for v in f['vertices']) < 18]) == 3
    assert result['status'].startswith('diagnostic only')
