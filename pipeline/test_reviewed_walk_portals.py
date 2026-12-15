import json
from pathlib import Path

import pytest
from parse_plan_pdf import main

ROOT = Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('relative, level, width, caption', [
    ('pipeline/inputs/1802-raleigh-ave/city/permit_plans.pdf', 1, 24/9, 'FLEX ROOM'),
    ('training/houses/803-herndon-ln/plans/803 HERNDON LN RECORD SET.pdf', 0, 54.16/18, 'RECESSED APPROACH'),
])
def test_reviewed_portals_keep_measured_span(tmp_path, relative, level, width, caption):
    pdf = ROOT/relative
    if not pdf.is_file():
        pytest.skip('private permit missing')
    main(str(pdf), str(tmp_path))
    floor = json.loads((tmp_path/'house.json').read_text())['floors'][level]
    opening, = [o for o in floor['openings'] if o.get('open_to') == caption]
    assert opening['width'] == pytest.approx(width, abs=.006)
    assert opening['threshold_extension_ft'] > 0
    assert sum('.reviewed-jamb' in w['id'] for w in floor['walls']) == (4 if level else 2)


def test_trim_requires_every_witnessed_band_and_preserves_the_returns():
    from copy import deepcopy
    from reviewed_walk_portals import trim_bands

    w = dict(id='p', a=[5, 12], b=[5, 2], t=.5, src='pdf:p9:pairs')
    f = dict(walls=[w], openings=[])
    before = deepcopy(f)
    band = (5, .5, w['src'])
    assert not trim_bands(f, 1, (6, 9), [band, (5.5, .5, w['src'])])
    assert f == before
    assert trim_bands(f, 1, (6, 9), [band])
    assert [(w['a'][1], w['b'][1]) for w in f['walls']] == [(6, 2), (12, 9)]
