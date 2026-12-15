from pathlib import Path
import shutil

import pytest
from scene_pipeline import run_placement


def test_registered_framing_and_opposing_elevations_install_only_a_partial_roof(tmp_path):
    name = '8510-basil-hayden-ln'
    seed = Path(__file__).resolve().parents[1]/'build/cold-address-setback-paired'/name
    if not (seed/'site-plan.json').exists():
        pytest.skip('Private permit replay unavailable')
    out = tmp_path/name
    out.mkdir()
    for key in ('site-plan', 'topo'):
        shutil.copy(seed/f'{key}.json', out/f'{key}.json')
    result = run_placement(name.replace('-', ' '), root=tmp_path)
    receipt = result['checks'].get('roof_reference_alignment', {})
    assert receipt.get('status') == 'registered', receipt
    assert [(x['source_page'], x['target_page']) for x in receipt['links']] == [(12, 9), (45, 12)]
    assert receipt['max_held_out_corner_in'] <= 2
    assert result['checks']['roof']['status'] == 'partial'
    assert result['house']['roof_facets']
    assert result['house']['roof_preview_caps']


def test_holdout_corner_detects_a_wrong_translation():
    from roof_reference_alignment import fit_runs
    # Axial runs in native drawing feet; endpoints belong to separate stations.
    runs = {0: [(0, 0, 10), (12, 1, 15), (24, 2, 21), (40, 4, 25)],
            1: [(0, 0, 17), (11, 3, 19), (22, 6, 25), (35, 8, 31)]}
    def translated(axis, k, l, h):
        a, b = (3, -2) if axis == 0 else (-2, 3)
        return k+a, l+b, h+b
    target = {axis: [translated(axis, *row) for row in values] for axis, values in runs.items()}
    assert fit_runs(runs, target)['offset_ft'] == pytest.approx([3, -2])
    target[0] = [(k+.5,l,h) for k,l,h in target[0]]  # x stations disagree with the y-run endpoints
    with pytest.raises(ValueError):
        fit_runs(runs, target)
