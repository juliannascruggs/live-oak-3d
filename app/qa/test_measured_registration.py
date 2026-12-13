"""Checks for native edge measurement and ground-referenced floor registration."""
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'pipeline'))
from camera_solve import Camera
from measure_landmarks import measure
from floor_registration import fit_upper_shift, summarize


def test_seed_is_not_the_measurement():
    image = np.zeros((170, 170), np.uint8)
    cv2.rectangle(image, (69, 72), (146, 145), 240, -1)
    a = measure(image, [64, 66], [0, 90], 12)
    b = measure(image, [73, 77], [0, 90], 12)
    np.testing.assert_allclose(a['pixel'], b['pixel'], atol=.3)
    np.testing.assert_allclose(a['pixel'], [68.5, 71.5], atol=1)
    assert len(a['segments']) == 2


def test_blank_roi_is_not_a_measurement():
    with pytest.raises(ValueError):
        measure(np.zeros((170, 170), np.uint8), [70, 70], [0, 90])


def test_upper_shift_recovers_both_axes_and_tests_withheld_corner():
    camera = Camera(np.array([[900, 40, 740], [0, 990, 500], [0, 0, 1.]]),
                    np.array([2.9,.18,.15]), np.array([1,2,50]), (),0)
    world = np.array([[0,14,0],[15,16,2],[15,20,2],[0,22,-10],[5,16,-10]])
    shift = [1.25, 0, -.5]
    pixels = camera.project(world + shift)[0]
    result = fit_upper_shift(camera, world, pixels, [False, False, False, True, True])
    np.testing.assert_allclose(result['delta_in'], [15,-6], atol=1e-6)
    assert result['validated']
    pixels[-1,0] += 37
    assert not fit_upper_shift(camera, world, pixels, [False, False, False, True, True])['validated']


def test_independent_views_and_permit_are_required():
    views = [dict(capture='P01', delta_in=[15,-6], validated=True),
             dict(capture='P01', delta_in=[15,-6], validated=True)]
    assert not summarize(views, [15,-6])['accepted']
    views.append(dict(capture='P04', delta_in=[14,-5], validated=True))
    assert not summarize(views,None)['accepted']
    assert summarize(views,[15,-6])['accepted']
    assert not summarize(views,[15,0])['accepted']
    views[-1] = dict(capture='P04', delta_in=[8,-5], validated=True)
    assert not summarize(views,[15,-6])['accepted']


def test_ground_camera_is_independent_of_upper_fit():
    from registration_audit import audit_registration

    camera = Camera(np.array([[1000,0,800],[0,1000,500],[0,0,1.]]),
                    np.array([2.9,.18,.15]), np.array([1,2,50]), (),0)
    ground = np.random.default_rng(7).uniform([0,0,-6], [25,10,6], (12,3))
    upper = np.array([[0,14,0],[15,16,2],[15,20,2],[0,22,-10],[5,16,-10]])
    world = np.vstack((ground,upper))
    pixels = camera.project(np.vstack((ground,upper+[1.25,0,-.5])))[0]
    controls = [dict(index=i, id=str(i), world=w, pixel=p, holdout=i in {10,11,15,16})
                for i,(w,p) in enumerate(zip(world,pixels,strict=True))]
    result = audit_registration('original', controls, set(range(12)), (1600,1000), False)
    assert result['camera_validated'] and result['validated']
    np.testing.assert_allclose(result['delta_in'], [15,-6], atol=1e-3)
    assert not audit_registration('original', controls, set(range(12)), (1600,1000), False,
                                  missing_holdout=True)['validated']
    controls[10]['pixel'] = pixels[10] + [35,0]
    assert not audit_registration('original', controls, set(range(12)), (1600,1000), False)['camera_validated']
