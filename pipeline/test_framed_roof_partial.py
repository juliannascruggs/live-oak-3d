"""Private source replay and roof acceptance mutations."""
import json
from copy import deepcopy
from pathlib import Path

import pymupdf
import pytest

ROOT = Path(__file__).resolve().parents[1]
NAME = '8510-basil-hayden-ln'
SEED = ROOT/'build/basil-roof-final'/NAME/'placement.json'
PDF = ROOT/'build/cold-address-setback'/NAME/'city/permit_plans.pdf'


@pytest.fixture(scope='module')
def source():
    if not SEED.exists() or not PDF.exists():
        pytest.skip('Private Record Set and placement receipt unavailable')
    return json.loads(SEED.read_text()), PDF


def test_registered_framing_installs_only_the_height_checked_subset(source):
    import roof_compile
    assert hasattr(roof_compile, 'install_framed_roof')
    placement, pdf = source
    house = deepcopy(placement['house'])
    with pymupdf.open(pdf) as doc:
        audit = roof_compile.install_framed_roof(doc, house, placement['checks']['roof_reference_alignment'], [3, 4, 5])
    assert audit['status'] == 'partial', audit
    assert len(house['roof_facets']) == len(audit['accepted']) > 0
    assert audit['withheld'] > 0
    assert all(len(f['profiles']) >= 2 and f['max_height_error_in'] <= 3 for f in audit['accepted'])
    assert house['roof_preview_caps']
    assert roof_compile.check_framed_subset(house['roof_facets'], audit['accepted']) == []
    for mutation in ('lift', 'remove', 'pitch'):
        defective = deepcopy(house['roof_facets'])
        if mutation == 'remove':
            defective.pop()
        else:
            x, y, z = defective[0]['vertices'][0]
            defective[0]['vertices'][0] = (x, y, z + (1 if mutation == 'lift' else .5*x - .3*y))
            if mutation == 'pitch':
                defective[0]['pitch'] = 8/12
        assert roof_compile.check_framed_subset(defective, audit['accepted']), mutation


def test_no_height_drawings_means_no_framed_roof(source):
    import roof_compile
    assert hasattr(roof_compile, 'install_framed_roof')
    placement, pdf = source
    house = deepcopy(placement['house'])
    with pymupdf.open(pdf) as doc:
        audit = roof_compile.install_framed_roof(doc, house, placement['checks']['roof_reference_alignment'], [4])
    assert audit['status'] == 'unverified'
    assert 'roof_facets' not in house
