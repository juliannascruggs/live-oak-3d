import pytest
from witnessed_stack import station_fit


def test_rigid_station_fit_uses_orthogonal_training_stations_and_checks_holdouts():
    result, error = station_fit([(0, 2, 12), (1, 3, 23)], [(0, 9, 19.05), (1, 20, 40.1)])
    assert result == (10, 20)
    assert error == pytest.approx(.1)


def test_translated_holdout_is_rejected():
    with pytest.raises(ValueError, match='holdout'):
        station_fit([(0, 2, 12), (1, 3, 23)], [(0, 9, 19.5), (1, 20, 40)])


def test_replay_uses_original_permit_and_preserves_slab(tmp_path):
    import json
    from pathlib import Path
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    name = '8510-basil-hayden-ln'
    seed = root/'build/cold-address-setback-paired'/name
    pdf = root/'build/cold-address-setback'/name/'city/permit_plans.pdf'
    if not (seed/'site-plan.json').is_file() or not pdf.is_file():
        pytest.skip('Private permit replay inputs unavailable')
    command = [sys.executable, str(root/'pipeline/resume_slab_stack.py'), str(seed), str(pdf), str(tmp_path),
               '--floors','7','9','--stair-notes','6','8','--elevations','3','4','5']
    subprocess.run(command, check=True)
    data = json.loads((tmp_path/'placement.json').read_text())
    lo, hi = data['house']['floors']
    from shapely.geometry import Polygon
    original = json.loads((seed/'site-plan.json').read_text())['structures'][0]['footprint']
    assert Polygon(lo['outline']).symmetric_difference(Polygon(original).buffer(0)).area < .001
    assert data['checks']['floor_to_slab']['held_out_overall_max_in'] < .3
    assert hi['z'] - lo['z'] == pytest.approx(121/12)
    assert lo['ceiling'] == hi['ceiling'] == pytest.approx(109/12)
    assert lo['stairs'][0]['risers'] == 16 and not hi['stairs']
    assert hi['stair_openings'][0]['poly'][0] == pytest.approx(lo['stairs'][0]['poly'][0])
    assert sum(o['kind'] == 'door' for f in (lo, hi) for o in f['openings']) == 18
    assert data['checks']['terrain_grade']['estimated'] and not data['checks']['terrain_grade']['datum_verified']
    wrong = tmp_path/'wrong.pdf'; wrong.write_bytes(b'wrong revision')
    command[3] = str(wrong)
    rejected = subprocess.run(command, capture_output=True, text=True)
    assert rejected.returncode and 'Permit bytes differ' in rejected.stderr
