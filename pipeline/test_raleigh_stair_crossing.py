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
    clip, = retained['under_stair']
    assert clip['start'] == pytest.approx(12.0263, abs=.003)
    assert clip['end'] == pytest.approx(15.226, abs=.003)
    # The tread crossing the low edge of the wall is the limiting one.
    assert clip['top'] == pytest.approx(4.9167, abs=.003)
    assert clip['src']


def test_partial_flight_without_upper_opening_does_not_cut_wall():
    from permit_under_stairs import clip_under_stair

    wall = dict(id='partition', a=[0, 5], b=[10, 5], t=.5)
    flight = dict(poly=[[4, 2], [6, 2], [6, 8], [4, 8]],
                  run_dir=[0, 1], steps=7, base_step=5)
    floor = dict(z=0, ceiling=9, openings=[])
    stair = dict(risers=18)
    assert not clip_under_stair(floor, {'z': 11.5}, stair, wall, flight, 'source')
    assert 'under_stair' not in wall
    assert clip_under_stair(floor, {'z': 11.5, 'stair_openings': [{'src': 'source'}]},
                            stair, wall, flight, 'source')
    assert wall['under_stair'][0]['top'] == pytest.approx(4.27778)
