import json
from pathlib import Path

import pytest
from parse_plan_pdf import main


def test_stair_dimension_is_not_a_wall_or_rail(tmp_path):
    pdf = Path(__file__).resolve().parents[1]/'pipeline/inputs/1802-raleigh-ave/city/permit_plans.pdf'
    if not pdf.is_file():
        pytest.skip('local permit not cached')
    main(str(pdf), str(tmp_path))
    floor = json.loads((tmp_path/'house.json').read_text())['floors'][0]
    stair, = floor['stairs']
    assert stair['risers'] == 18
    retained, = [w for w in floor['walls'] if w['id'] == 'w0_16']
    assert retained['src'] == 'pdf:p8:fill'
    assert retained['t'] == pytest.approx(4.2/9, abs=.002)
    assert not any(w['id'] == 'w0_21' for w in floor['walls']), 'dimension/tread pair is not a rail or wall'
