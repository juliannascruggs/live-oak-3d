"""Estimate horizontal upper-floor translation with ground cameras frozen."""
import numpy as np
from scipy.optimize import least_squares


def fit_upper_shift(camera, world, image, holdout, limit_px=5):
    world, image = np.asarray(world, dtype=float), np.asarray(image, dtype=float)
    holdout = np.asarray(holdout, dtype=bool)
    if sum(~holdout) < 3 or sum(holdout) < 2 or world.shape != (len(image), 3):
        raise ValueError('Need three upper targets and two independent upper holdouts')

    def residual(p):
        return camera.project(world + [p[0],0,p[1]])[0] - image

    fit = least_squares(lambda p: residual(p)[~holdout].ravel(), [0.,0.], bounds=(-6,6))
    err = np.linalg.norm(residual(fit.x), axis=1)
    before = np.linalg.norm(residual([0,0]), axis=1)
    singular = np.linalg.svd(fit.jac, compute_uv=False)
    depths = camera.project(world + [fit.x[0],0,fit.x[1]])[1]
    return {'delta_in': (fit.x*12).tolist(), 'before_px':before.tolist(), 'after_px':err.tolist(),
            'min_sensitivity_px_per_in':float(singular[-1]/12),
            'validated':bool(fit.success and not np.any(fit.active_mask) and min(depths)>0 and
                             singular[-1]/12 >= .5 and max(err) <= limit_px)}


def summarize(views, permit_delta_in, tolerance_in=3):
    independent = {v['capture']:v['delta_in'] for v in views if v['validated']}
    rows = np.array(list(independent.values()), dtype=float)
    spread = np.ptp(rows,axis=0) if len(rows) >= 2 else None
    consistent = spread is not None and bool(np.all(spread<=tolerance_in))
    permit_agrees = (permit_delta_in is not None and len(rows) >= 2 and
                     bool(np.all(abs(rows-permit_delta_in)<=tolerance_in)))
    return {'count':len(rows), 'spread_in':None if spread is None else spread.tolist(),
            'mean_delta_in':rows.mean(0).tolist() if len(rows) else None,
            'permit_delta_in':permit_delta_in, 'accepted':consistent and permit_agrees}
