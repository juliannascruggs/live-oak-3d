"""Centered Manhattan camera from image lines and two known 3D junctions.

Axis labels identify wall directions in the model frame. A rough room eye
breaks discrete sign ambiguity; neither it nor held-out points enters the fit.
All image measurements and thresholds are in native export pixels.
"""
from itertools import product
import math

import cv2
import numpy as np
from scipy.optimize import least_squares


def project(k, r, eye, world):
    xyz = (np.asarray(world) - eye) @ r.T
    if np.any(xyz[:, 2] <= 0):
        raise ValueError('Known feature behind camera')
    uv = xyz @ k.T
    return uv[:, :2] / uv[:, 2:]


def solve(size, segments, fit_world, fit_uv, eye_hint, check_world, check_uv):
    w, h = size
    if min(w, h) <= 0:
        raise ValueError('Invalid source raster')
    center = np.array(size) / 2
    p = np.asarray([seg for _, seg in segments], dtype=float) - center
    axes = np.array([axis for axis, _ in segments], dtype=int)
    if not np.isfinite(p).all() or not np.isin(axes, [0, 1, 2]).all():
        raise ValueError('Invalid photo edge or Manhattan axis')
    if any(sum(axes == i) < 2 for i in range(3)):
        raise ValueError('Need at least two supported lines per Manhattan axis')
    lines = np.cross(np.c_[p[:, 0], np.ones(len(p))], np.c_[p[:, 1], np.ones(len(p))])
    length = np.linalg.norm(lines[:, :2], axis=1)
    if min(length) < 8:
        raise ValueError('Photo segments too short')
    lines /= length[:, None]
    # Homogeneous vanishing points remain valid when a direction is parallel
    # to the image (e.g. level verticals); use normalized raster coordinates.
    norm_lines = lines * [1, 1, 1/w]
    vps = []
    for i in range(3):
        _, singular, vt = np.linalg.svd(norm_lines[axes == i], full_matrices=True)
        if singular[1] < .012:
            raise ValueError('Line support does not span the image for an axis')
        vps.append(vt[-1])
    vps = np.array(vps).T

    def rotation(q):
        return cv2.Rodrigues(np.asarray(q))[0]

    def residual(x):
        r = rotation(x[:3])
        d = r[:, axes].T
        f = np.exp(x[3]) * w
        # Symmetric endpoint-to-line angle residual, converted into equivalent
        # pixel drift over each observed segment (not distance to a distant VP).
        mid = p.mean(axis=1)
        tangent = f*d[:, :2] - mid*d[:, 2:]
        return (f*np.sum(lines[:, :2]*d[:, :2], axis=1) + lines[:, 2]*d[:, 2]) * length / np.maximum(1e-8, np.linalg.norm(tangent, axis=1))

    candidates = []
    for f0 in (.45, .75, 1.25):
        u, _, vt = np.linalg.svd(np.diag([1/f0, 1/f0, 1]) @ vps)
        seed_r = u @ vt
        if np.linalg.det(seed_r) < 0:
            seed_r[:, 0] *= -1
        result = least_squares(residual, np.r_[cv2.Rodrigues(seed_r)[0].ravel(), np.log(f0)],
                               bounds=([-np.inf]*3+[np.log(.3)], [np.inf]*3+[np.log(2.5)]),
                               loss='soft_l1', f_scale=1., max_nfev=250)
        candidates.append(result)
    best = min(candidates, key=lambda q:q.cost)
    conditioning = np.linalg.svd(best.jac, compute_uv=False)
    if not best.success or conditioning[-1] < 1e-4 * conditioning[0] or best.active_mask[3]:
        raise ValueError('Photo lines do not constrain a focal length inside the supported range')
    f = float(np.exp(best.x[3])*w)
    k = np.array([[f, 0, center[0]], [0, f, center[1]], [0, 0, 1]])
    base = rotation(best.x[:3])
    if len(fit_world) != 2 or len(check_world) < 2:
        raise ValueError('Need two anchors and at least two separate held-out junctions')
    world = np.asarray(fit_world, dtype=float)
    check_world = np.asarray(check_world, dtype=float)
    if len(np.unique(np.vstack([world, check_world]), axis=0)) != 2 + len(check_world):
        raise ValueError('Fit and verification junctions must be distinct')
    rays = np.c_[(np.asarray(fit_uv)-center)/f, np.ones(2)]
    fits = []
    for x, y in product([-1, 1], repeat=2):
        r = base @ np.diag([x, y, x*y])
        # World eye lies at the closest common point of two backprojected rays.
        d = rays @ r
        d /= np.linalg.norm(d, axis=1)[:, None]
        a = np.eye(3) - d[:, :, None]*d[:, None, :]
        if np.linalg.svd(a.reshape(-1, 3), compute_uv=False)[-1] < .015:
            continue
        eye = np.linalg.lstsq(a.reshape(-1, 3), np.einsum('ijk,ik->ij', a, world).ravel(), rcond=None)[0]
        if not 2 <= eye[1] - eye_hint[1] + 5 <= 9:
            continue
        try:
            pred = project(k, r, eye, world)
        except ValueError:
            continue
        err = np.linalg.norm(pred-fit_uv, axis=1)
        fits.append((np.linalg.norm(eye-eye_hint), eye, r, err))
    if not fits:
        raise ValueError('No forward-facing pose near floor with well-separated anchors')
    # Distance is only a tie-breaker among similarly supported sign choices.
    best_fit = min(max(v[3]) for v in fits)
    _, eye, r, err = min((v for v in fits if max(v[3]) <= best_fit + 1), key=lambda v:v[0])
    # Refine rotation, camera position and focal length together on the
    # measured lines and fit anchors ONLY. Apply sign ambiguity to the
    # starting rotation; line residuals are sign-invariant in the loss.
    def joint(x):
        f1 = np.exp(x[3])*w
        k1 = np.array([[f1, 0, center[0]], [0, f1, center[1]], [0, 0, 1]])
        xyz = (world-x[4:]) @ rotation(x[:3]).T
        uv = xyz @ k1.T
        return np.r_[residual(x), ((uv[:, :2] / np.maximum(xyz[:, 2:], 1e-4))-fit_uv).ravel()]

    refined = least_squares(joint, np.r_[cv2.Rodrigues(r)[0].ravel(), np.log(f/w), eye],
                            bounds=([-np.inf]*3+[np.log(.3)]+[-np.inf]*3,
                                    [np.inf]*3+[np.log(2.5)]+[np.inf]*3),
                            loss='soft_l1', f_scale=1., max_nfev=250)
    if not refined.success or refined.active_mask[3]:
        raise ValueError('Joint camera refinement did not converge inside the focal range')
    r, f, eye = rotation(refined.x[:3]), float(np.exp(refined.x[3])*w), refined.x[4:]
    k[0, 0] = k[1, 1] = f
    err = np.linalg.norm(project(k, r, eye, world)-fit_uv, axis=1)
    prediction = project(k, r, eye, check_world)
    check_err = np.linalg.norm(prediction-check_uv, axis=1)
    line_rms = float(np.sqrt(np.mean(residual(refined.x)**2)))
    verified = bool(max(check_err) <= 5 and max(err) <= 5 and line_rms <= 2)
    return {'method':'manhattan-two-anchor', 'validated':verified, 'size_px':list(size),
            'intrinsics':k.tolist(), 'rotation':cv2.Rodrigues(r)[0].ravel().tolist(), 'eye_ft':eye.tolist(),
            'line_rms_px':line_rms, 'fit_max_px':float(max(err)),
            'controls':[{'role':'holdout', 'projected_px':q.tolist(), 'error_px':float(e)} for q,e in zip(prediction,check_err)],
            'status':'VALIDATED' if verified else 'UNVERIFIED'}


def detect_segments(gray, hints):
    """Select actual LSD support near each named approximate edge segment."""
    detected = cv2.createLineSegmentDetector().detect(gray)[0]
    if detected is None:
        raise ValueError('No straight lines detected in photo')
    segments = detected.reshape(-1,2,2)
    lengths = np.linalg.norm(segments[:,1]-segments[:,0], axis=1)
    out = []
    for hint in hints:
        a, b = np.array(hint['seed'])
        length = np.linalg.norm(b-a)
        if length < 12:
            raise ValueError('Line seed too short')
        u = (b-a)/length
        n = np.array([-u[1],u[0]])
        delta = segments-a
        perp = delta @ n
        parallel = np.sort(delta @ u, axis=1)
        overlap = np.maximum(0, np.minimum(length,parallel[:,1])-np.maximum(0,parallel[:,0]))
        distance = np.abs(perp).max(axis=1)
        angle = np.abs(perp[:,1]-perp[:,0])/lengths
        valid = np.where((distance <= hint.get('radius',8)) & (angle < math.sin(math.radians(10))) & (overlap >= .35*length))[0]
        if not len(valid):
            raise ValueError(f"No photo line support: {hint['id']}")
        idx = min(valid, key=lambda i: distance[i] - .035*overlap[i])
        out.append((hint['axis'],segments[idx].tolist()))
    return out
