"""Cold-editor QA target controls; change captured world geometry, never the model files.

Run with: uv run --with pytest --with playwright --with ezdxf --with shapely --with pillow pytest -q app/qa/test_owner_targets.py
"""
import os
from copy import deepcopy

import pytest
from playwright.sync_api import sync_playwright

from design_tool_outdoor import editor, serve
from owner_interior import check as check_interior
from plan_overlay import APP, CAPTURE, Source, measure, overlay_checks


@pytest.fixture(scope='module')
def scene():
    with sync_playwright() as p, serve(APP) as url:
        browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=[
            '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        with editor(browser, url) as page:
            rows = page.evaluate(CAPTURE, dict(bounds=[-5, -27, 66, 5], width=640, height=400))['rows']
        browser.close()
    return Source(), rows


def patio(rows):
    matches = [r for r in rows[0] if r['kind'] == 'glazing' and r.get('facadeWall') == 'Facade 12'
               and set(r.get('planIds') or ()) == {'F1-W11-45', 'F1-W11-117'}]
    assert len(matches) == 1
    return matches[0]


def patio_results(source, rows):
    details = measure(source, rows)[0][0]['doors']['details']
    return [details[k] for k in ('465:467', '471:473')]


def test_patio_matches_both_raw_spans_without_photo_waiver(scene):
    source, rows = scene
    results = patio_results(source, rows)
    assert all(r['pass'] for r in results), results


@pytest.mark.parametrize('mistake', ['136-inch span', 'four-inch shift', 'one panel', 'solid wall at shared jamb', 'missing slider'])
def test_patio_rejects_real_mistakes(scene, mistake):
    source, original = scene
    rows = deepcopy(original)
    slider = patio(rows)
    pts = slider['pts']
    end = max(z for _, _, z in pts)
    if mistake == 'missing slider':
        rows[0].remove(slider)
    elif mistake == 'solid wall at shared jamb':
        # An obstruction at the seams of the two old per-half clearance masks.
        rows[0].append({'kind': 'wall', 'pts': [(x, y, z) for x in (0, .58) for y in (0, 8)
                                              for z in (-6.6, -6.56)]})
    else:
        slider['pts'] = [(x, y, z + 4/12 if mistake == 'four-inch shift' else
                          end + (z-end) * (136/144 if mistake == '136-inch span' else .5))
                         for x, y, z in pts]
    results = patio_results(source, rows)
    assert all(not r['pass'] for r in results), results
    if mistake == 'solid wall at shared jamb':
        assert all(r['blocked'] and r['offsetIn'] <= 3 for r in results), results


def interior_results(source, rows):
    return check_interior(source, rows, overlay_checks({'floors': measure(source, rows)[0]}))


def test_kitchen_accepts_visible_base_cabinet_run(scene):
    source, rows = scene
    result = interior_results(source, rows)['kitchenFit']
    assert result['pass'], result


@pytest.mark.parametrize('mistake', ['remove', 'shift along', 'shift forward'])
def test_kitchen_rejects_broken_cabinet_run(scene, mistake):
    source, original = scene
    rows = deepcopy(original)
    modules = [r for r in rows[0] if r['name'].startswith('Kitchen · Back base cabinets · Module ')]
    assert len(modules) == 5
    module = modules[2]
    if mistake == 'remove':
        rows[0].remove(module)
    else:
        module['pts'] = [(x + (.25 if mistake == 'shift along' else 0), y,
                          z + (.25 if mistake == 'shift forward' else 0)) for x, y, z in module['pts']]
    checks = interior_results(source, rows)['kitchenFit']['checks']
    assert not checks['cabinetRun'], checks
    assert checks['island'] and checks['noPartition'], checks


def test_laundry_matches_permit_wd_closet(scene):
    source, rows = scene
    result = interior_results(source, rows)['laundryFit']
    assert result['pass'], result


@pytest.mark.parametrize('mistake, failed_check', [
    ('old A/C bay', 'washer'), ('outside W/D closet', 'dryer'),
    ('unstacked', 'stack'), ('door removed', 'door'),
])
def test_laundry_rejects_real_mistakes(scene, mistake, failed_check):
    source, original = scene
    rows = deepcopy(original)
    appliances = [r for r in rows[1] if r['name'] in ('Washer', 'Dryer')]
    assert len(appliances) == 2
    if mistake == 'door removed':
        doors = [r for r in rows[1] if r['kind'] == 'door' and r['source'] == 'fpg:A28/A2A']
        assert len(doors) == 1
        rows[1].remove(doors[0])
    else:
        for r in appliances:
            if mistake == 'old A/C bay':
                x, z = min(x for x, _, _ in r['pts']), min(z for _, _, z in r['pts'])
                ac_x, ac_z = source.line('9D1', 1)[1]
                dx, dy, dz = ac_x-x, 0, ac_z-z
            elif r['name'] == 'Dryer':
                dx, dy, dz = (3, 0, 0) if mistake == 'outside W/D closet' else (0, .1, 0)
            else:
                continue
            r['pts'] = [(x+dx, y+dy, z+dz) for x,y,z in r['pts']]
    checks = interior_results(source, rows)['laundryFit']['checks']
    assert not checks[failed_check], checks
    if mistake == 'old A/C bay':
        assert not checks['dryer'], checks
    assert checks['door'] == (mistake != 'door removed'), checks


@pytest.mark.parametrize('change', ['unchanged', 'removed', 'shifted four inches', 'merged with slider'])
def test_living_window_matches_measured_jambs(scene, change):
    source, original = scene
    rows = deepcopy(original)
    window, = [r for r in rows[0] if r.get('openingId') == 'F1-W11-0' and r['kind'] == 'glazing']
    if change == 'removed':
        rows[0].remove(window)
    elif change == 'shifted four inches':
        window['pts'] = [(x,y,z+4/12) for x,y,z in window['pts']]
    elif change == 'merged with slider':
        window['pts'] += patio(rows)['pts']
    result = interior_results(source, rows)['livingFit']['checks']
    assert result['distinctLeftOfSliderWindow'] == (change == 'unchanged'), result


@pytest.mark.parametrize('missing_support', [False, True])
def test_primary_desk_construction(scene, missing_support):
    source, original = scene
    rows = deepcopy(original)
    if missing_support:
        rows[1].remove(next(r for r in rows[1] if r['name'] == 'Desk base'))
    result = interior_results(source, rows)['primaryDeskConstruction']
    assert result['pass'] == (not missing_support), result
