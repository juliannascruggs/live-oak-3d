"""Metric pinhole calibration from independently identified 3D/2D controls.

Assumes square pixels, centered principal point, and corrected/negligible lens
 distortion. Do not use an opening being measured as a pose control.
"""
from dataclasses import dataclass
from itertools import combinations, islice

import cv2
import numpy as np
from scipy.optimize import least_squares


@dataclass
class Camera:
    matrix: np.ndarray
    rotation: np.ndarray  # Rodrigues, world -> OpenCV camera
    translation: np.ndarray
    inliers: tuple
    rms_px: float

    @property
    def eye(self):
        return -cv2.Rodrigues(self.rotation)[0].T @ self.translation

    def project(self, points):
        points = np.array(points, dtype=float).reshape(-1, 3)
        xyz = points @ cv2.Rodrigues(self.rotation)[0].T + self.translation
        uvw = xyz @ self.matrix.T
        return uvw[:, :2] / uvw[:, 2:], xyz[:, 2]


def _spatial(points):
    s = np.linalg.svd(points - points.mean(axis=0), compute_uv=False)
    return s[-1] > .01 * s[0] > 0


def solve_camera(world, image, size, threshold_px=5):
    world = np.ascontiguousarray(world, dtype=float)
    image = np.ascontiguousarray(image, dtype=float)
    w, h = size
    if (world.ndim != 2 or world.shape[1] != 3 or len(world) < 6
            or image.shape != (len(world), 2) or min(w, h, threshold_px) <= 0
            or not np.isfinite(world).all() or not np.isfinite(image).all()
            or len(np.unique(world, axis=0)) != len(world) or not _spatial(world)):
        raise ValueError('Need at least six distinct noncoplanar controls')
    scale = max(w, h)

    def intrinsic(f):
        return np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1.]])

    def residual(p, ids):
        return (cv2.projectPoints(world[ids], p[:3], p[3:6], intrinsic(np.exp(p[6])), None)[0][:, 0] - image[ids]).ravel()

    best = None
    all_ids = np.arange(len(world))
    for f in np.geomspace(.4 * scale, 4 * scale, 25):
        # At a trial focal length allow loose consensus to seed joint refinement.
        ok, r, t, inliers = cv2.solvePnPRansac(world, image, intrinsic(f), None,
            iterationsCount=300, reprojectionError=max(2 * threshold_px, .015 * scale),
            flags=cv2.SOLVEPNP_EPNP)
        if not ok or inliers is None or len(inliers) < 6:
            continue
        params = np.r_[r.ravel(), t.ravel(), np.log(f)]
        ids = inliers.ravel()
        for loss in ('soft_l1', 'linear', 'linear'):
            if len(ids) < max(6, np.ceil(.65 * len(world))) or not _spatial(world[ids]):
                break
            fit = least_squares(residual, params, args=(ids,), loss=loss, f_scale=threshold_px,
                bounds=([-np.inf] * 6 + [np.log(.25 * scale)], [np.inf] * 6 + [np.log(6 * scale)]),
                max_nfev=100)
            params = fit.x
            err = np.linalg.norm(residual(params, all_ids).reshape(-1, 2), axis=1)
            ids = np.flatnonzero(err <= threshold_px)
        else:
            if len(ids) < max(6, np.ceil(.65 * len(world))) or not _spatial(world[ids]):
                continue
            rms = float(np.sqrt(np.mean(err[ids] ** 2)))
            camera = Camera(intrinsic(np.exp(params[6])), params[:3], params[3:6], tuple(map(int, ids)), rms)
            if min(camera.project(world)[1]) <= 0:
                continue
            score = (-len(ids), rms)
            if best is None or score < best[0]:
                best = score, camera
    if best is None:
        raise ValueError('No noncoplanar camera consensus at the requested pixel tolerance')
    return best[1]


def solve_projective(world, image, size, threshold_px=5):
    """Fit the effective pinhole camera of a projectively edited export."""
    world, image = np.asarray(world, dtype=float), np.asarray(image, dtype=float)
    w, h = size
    n = len(world)
    if (world.shape != (n, 3) or image.shape != (n, 2) or n < 8
            or not np.isfinite(world).all() or not np.isfinite(image).all()
            or not _spatial(world) or min(w, h, threshold_px) <= 0):
        raise ValueError('Need at least eight noncoplanar projective controls')
    center = world.mean(0)
    scale = np.linalg.norm(world-center, axis=1).mean()
    transform = np.eye(4)
    transform[:3, :3] /= scale
    transform[:3, 3] = -center/scale
    xyz = np.c_[world, np.ones(n)] @ transform.T
    picture = np.array([[w,0,w/2],[0,w,h/2],[0,0,1.]])
    uv = (image-[w/2,h/2])/w
    design = np.zeros((n,2,12))
    design[:,0,:4] = xyz
    design[:,1,4:8] = xyz
    design[:,:,8:] = -uv[:,:,None]*xyz[:,None,:]

    def fit(ids):
        _, s, v = np.linalg.svd(design[list(ids)].reshape(-1,12), full_matrices=False)
        if s[-2] < 1e-5*s[0]:
            return None
        m = picture @ v[-1].reshape(3,4) @ transform
        if np.linalg.det(m[:,:3]) < 0:
            m = -m
        k,r,eye4,*_ = cv2.decomposeProjectionMatrix(m)
        if abs(k[2,2]) < 1e-9 or abs(eye4[3,0]) < 1e-9:
            return None
        k /= k[2,2]
        if not (.25*w < min(k[0,0],k[1,1]) <= max(k[0,0],k[1,1]) < 6*w):
            return None
        camera = Camera(k,cv2.Rodrigues(r)[0].ravel(),(-r @ eye4[:3,0]/eye4[3,0]),(),0.)
        points, depths = camera.project(world)
        if min(depths) <= 0:
            return None
        return camera, np.linalg.norm(points-image,axis=1)

    rng = np.random.default_rng(43)
    candidates = ([tuple(range(n))] + (list(islice(combinations(range(n), 6),400)) if n <= 11 else
                  [tuple(rng.choice(n,6,replace=False)) for _ in range(400)]))
    best = None
    for sample in candidates:
        result = fit(sample)
        if result is None:
            continue
        _, error = result
        ids = np.flatnonzero(error <= threshold_px)
        if len(ids) < max(8, np.ceil(.75*n)) or not _spatial(world[ids]):
            continue
        result = fit(ids)
        if result is None:
            continue
        camera, error = result
        ids = np.flatnonzero(error <= threshold_px)
        if len(ids) < max(8, np.ceil(.75*n)) or not _spatial(world[ids]):
            continue
        # DLT minimizes an algebraic error. Refine the consensus in actual
        # image pixels, without letting held-out points enter the fit.
        k = camera.matrix
        seed = np.r_[camera.rotation, camera.translation, k[0,0], k[1,1], k[0,1], k[:2,2]]

        def calibrated(p):
            fx, fy, skew, cx, cy = p[6:]
            return Camera(np.array([[fx, skew, cx], [0, fy, cy], [0, 0, 1.]]), p[:3], p[3:6], (), 0.)

        refined = least_squares(lambda p: (calibrated(p).project(world[ids])[0]-image[ids]).ravel(),
                                seed, x_scale='jac', max_nfev=120)
        if refined.success:
            candidate = calibrated(refined.x)
            pixels, depths = candidate.project(world)
            delta = np.linalg.norm(pixels-image, axis=1)
            valid = np.flatnonzero(delta <= threshold_px)
            focal = np.diag(candidate.matrix)[:2]
            if (min(depths) > 0 and min(focal) > .25*w and max(focal) < 6*w
                    and len(valid) >= len(ids) and _spatial(world[valid])
                    and (len(valid) > len(ids) or np.linalg.norm(delta[valid]) <= np.linalg.norm(error[ids]))):
                camera, error, ids = candidate, delta, valid
        camera.inliers = tuple(map(int,ids))
        camera.rms_px = float(np.sqrt(np.mean(error[ids]**2)))
        score = (-len(ids),camera.rms_px)
        if best is None or score < best[0]:
            best = score,camera
    if best is None:
        raise ValueError('No projective camera consensus at the requested pixel tolerance')
    return best[1]


def intersect_plane(camera, pixel, point, normal):
    """Back-project one image observation onto its known facade plane."""
    ray = cv2.Rodrigues(camera.rotation)[0].T @ np.linalg.solve(camera.matrix, [*pixel, 1])
    normal = np.asarray(normal, dtype=float)
    denom = normal @ ray
    if abs(denom) <= .05 * np.linalg.norm(normal) * np.linalg.norm(ray):
        raise ValueError('Ray is too shallow to measure the facade')
    depth = normal @ (np.asarray(point) - camera.eye) / denom
    if depth <= 0:
        raise ValueError('Facade intersection is behind camera')
    return camera.eye + ray * depth


def compare_jambs(camera, pixels, start, end, plan_span, scene_span, tol_ft=.5):
    """Compare both jambs in wall-local feet, independent of which way the photo faces."""
    start, end = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
    tangent = end - start
    if abs(tangent[1]) > 1e-6 or np.linalg.norm(tangent) < 1e-6:
        raise ValueError('Expected a horizontal, nonzero wall axis')
    tangent /= np.linalg.norm(tangent)
    normal = np.cross(tangent, [0, 1, 0])
    observed = np.sort([(intersect_plane(camera, p, start, normal) - start) @ tangent for p in pixels])
    if observed.shape != (2,) or not np.isfinite(observed).all():
        raise ValueError('Expected two finite jamb observations')
    plan_error, scene_error = np.asarray(plan_span) - observed, np.asarray(scene_span) - observed
    return {'photo_ft': observed.tolist(), 'plan_ft': list(plan_span), 'scene_ft': list(scene_span),
            'plan_minus_photo_ft': plan_error.tolist(), 'scene_minus_photo_ft': scene_error.tolist(),
            'pass': bool(max(abs(plan_error).max(), abs(scene_error).max()) <= tol_ft)}
