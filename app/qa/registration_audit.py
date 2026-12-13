"""Independent ground-only camera audit; never calibrate on the moving story."""
import numpy as np

from camera_solve import solve_camera, solve_projective
from floor_registration import fit_upper_shift


def audit_registration(key, controls, ground, size, edited, *, matrix=None, missing_holdout=False):
    row = {'capture':key, 'camera_validated':False, 'validated':False,
           'camera_model':'projective' if edited else 'exif-fixed' if matrix is not None else 'pinhole'}
    g = [c for c in controls if c['index'] in ground]
    fixed = [c for c in g if not c.get('holdout')]
    hold = [c for c in g if c.get('holdout')]
    row.update(ground_fit_count=len(fixed), ground_holdout_count=len(hold))
    if missing_holdout:
        row['missing_holdout'] = True
    if len(fixed) < (8 if edited else 6):
        return {**row, 'reason':'Not enough measured ground-floor controls'}
    w, p = zip(*[(c['world'],c['pixel']) for c in fixed])
    try:
        camera = solve_projective(w,p,size,5) if edited else solve_camera(w,p,size,5,matrix=matrix)
    except ValueError as exc:
        return {**row, 'reason':str(exc)}
    row['ground_fit_rms_px'] = camera.rms_px
    if len(hold) < 2 or missing_holdout:
        return {**row, 'reason':'Need all designated holdouts and at least two independent ground-floor holdouts'}
    xy, depths = camera.project([c['world'] for c in hold])
    row['ground_holdout_px'] = np.linalg.norm(xy - [c['pixel'] for c in hold],axis=1).tolist()
    if min(depths)<=0 or max(row['ground_holdout_px'])>5:
        return {**row, 'reason':'Ground camera failed withheld controls'}
    row['camera_validated'] = True
    upper = [c for c in controls if c['index'] not in ground]
    try:
        result = fit_upper_shift(camera,[c['world'] for c in upper], [c['pixel'] for c in upper],
                                 [c.get('holdout',False) for c in upper])
    except ValueError as exc:
        return {**row, 'reason':str(exc)}
    return {**row, **result, 'upper_landmarks':[c['id'] for c in upper]}
