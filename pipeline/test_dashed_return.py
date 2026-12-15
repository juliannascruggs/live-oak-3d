from pathlib import Path

import pymupdf
import pytest

from floor_viewports import split_viewports
from parse_plan_pdf import parse_sheet
from permit_stairs import upper_return


PDF = Path(__file__).resolve().parents[1] / 'build/cold-address-final/1703-pasadena-dr/city/permit_plans.pdf'


@pytest.mark.parametrize('erase', [False, True])
def test_pasadena_return_requires_shared_dashed_bank(erase):
    if not PDF.exists():
        pytest.skip('Private permit replay input not available')
    with pymupdf.open(PDF) as doc:
        views = split_viewports(doc[2])
        if erase:
            orig = views[1][2].get_drawings
            views[1][2].get_drawings = lambda: [p for p in orig() if not (
                p['rect'].width < .05 and 8.9 < p['rect'].height < 9.1
                and 1306 < p['rect'].x0 < 1420 and 1054 < p['rect'].y0 < 1111)]
        lo, hi = [parse_sheet(view, 2, ppf, lvl, [], unit='VIEWPORT') for lvl, ppf, view in views]
        hi.update(z=11.5, datum_src='pdf:pp6–7:written assembly')
    result = upper_return(lo, hi)
    if erase:
        assert result is None
        return
    assert result is not None
    stair, shift = result
    assert stair['risers'] == 18
    assert 12 * 11.5 / stair['risers'] == pytest.approx(7.667, abs=.001)
    assert shift == pytest.approx((-49.7533, 0), abs=.03)
    assert len(stair['flights']) == 2
