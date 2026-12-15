"""Photo-only, square-pixel Manhattan calibration (fixed horizontal center).

An effective pinhole is not assumed to exist for every edited listing export.
All line distances below are expressed relative to native photo width.
"""
from itertools import combinations

import cv2
import numpy as np
from scipy.optimize import least_squares


def line_error(vps, lines, mid, lengths):
    """Equivalent endpoint drift, valid also for a vanishing point at infinity."""
    tangent = vps[None, :, :2] - mid[:, None, :] * vps[None, :, 2:]
    return (lines @ vps.T) * lengths[:, None] / np.maximum(1e-9, np.linalg.norm(tangent, axis=2))


def unpack(p):
    f, cy = np.exp(p[3]), p[4]
    k = np.array([[f, 0, 0], [0, f, cy], [0, 0, 1]])
    return k, (k @ cv2.Rodrigues(p[:3])[0]).T


def fit_lens(segments, size):
    """Infer fixed K from three supported orthogonal vanishing directions or abstain."""
    w, h = size
    center = np.array([w, h]) / 2
    s = (np.asarray(segments, float).reshape(-1, 2, 2) - center) / w
    length = np.linalg.norm(s[:, 1] - s[:, 0], axis=1)
    order = np.argsort(-length, kind='stable')
    order = order[length[order] >= .033][:86]
    s, length = s[order], length[order]
    if len(s) < 9:
        raise ValueError('Too few long photo lines for lens calibration')
    mid = s.mean(axis=1)
    lines = np.cross(np.c_[s[:, 0], np.ones(len(s))], np.c_[s[:, 1], np.ones(len(s))]) / length[:, None]
    # Keep geometric support rather than counting two overlapping LSD edges on a single stripe.
    a, b = np.triu_indices(len(s), 1)
    sep = (np.abs(np.sum(lines[a,:2]*mid[b], axis=1)+lines[a,2]) +
           np.abs(np.sum(lines[b,:2]*mid[a], axis=1)+lines[b,2])) / 2
    candidate = np.cross(lines[a[sep>.032]], lines[b[sep>.032]])
    if not len(candidate):
        raise ValueError('No spatially separated photo lines')
    candidate /= np.linalg.norm(candidate, axis=1)[:, None]
    errors = np.abs(line_error(candidate, lines, mid, length))
    score = np.sum(np.maximum(0, 1-errors/.003) * length[:, None], axis=0)
    shortlist = []
    for i in np.argsort(-score, kind='stable'):
        v = candidate[i]
        if len(shortlist) and np.max(np.abs(np.asarray(shortlist) @ v)) > .99993:
            continue
        if (errors[:, i] < .003).sum() >= 3:
            shortlist.append(v)
        if len(shortlist) >= 28:
            break
    seeds = []
    for triplet in combinations(shortlist, 3):
        v = np.asarray(triplet)
        ij = ((0,1),(0,2),(1,2))
        # v_i^T K^-T K^-1 v_j = 0, linear in f^2+cy^2 and cy.
        eq = np.array([[v[i,2]*v[j,2], -(v[i,1]*v[j,2]+v[j,1]*v[i,2])] for i,j in ij])
        rhs = -np.array([v[i,:2] @ v[j,:2] for i,j in ij])
        aa = eq.T @ eq
        if np.linalg.det(aa) < 1e-9:
            continue
        ff, cy = np.linalg.solve(aa, eq.T@rhs)
        f2 = ff-cy*cy
        if not .29**2 < f2 < 2.35**2 or abs(cy) > .28*h/w or np.max(np.abs(eq@[ff,cy]-rhs)) > .05:
            continue
        f = np.sqrt(f2)
        rays = np.c_[v[:,0]/f, (v[:,1]-cy*v[:,2])/f, v[:,2]].T
        u, _, vt = np.linalg.svd(rays / np.linalg.norm(rays, axis=0))
        r = u@vt
        if np.linalg.det(r) < 0:
            r[:, -1] *= -1
        p = np.r_[cv2.Rodrigues(r)[0].ravel(), np.log(f), cy]
        _, vp = unpack(p)
        e = np.abs(line_error(vp, lines, mid, length))
        axis = e.argmin(1)
        close = e.min(1) < .006
        if min(np.bincount(axis[close], minlength=3)) >= 3:
            seeds.append((float(np.sum(length*np.maximum(0,1-e.min(1)/.006))),p))
    fits = []
    for _, p in sorted(seeds, key=lambda x: -x[0])[:18]:
        for tol in (.008,.004,.003):
            e = np.abs(line_error(unpack(p)[1], lines, mid, length))
            axis = e.argmin(1)
            use = np.flatnonzero(e.min(1) < tol)
            if min(np.bincount(axis[use], minlength=3)) < 3:
                break

            def residual(q, ids):
                _, vp = unpack(q)
                return w*line_error(vp, lines[ids], mid[ids], length[ids])[np.arange(len(ids)),axis[ids]]

            sol = least_squares(residual, p, args=(use,), loss='soft_l1', f_scale=1.1, max_nfev=30)
            p = sol.x
        else:
            k, _ = unpack(p)
            groups = [use[axis[use] == a] for a in range(3)]
            if not .30 < k[0,0] < 2.30 or abs(p[4]) > .25*h/w:
                continue
            if any(np.ptp(mid[g] @ np.mean(lines[g,:2] * np.sign(lines[g,:2] @ lines[g[0],:2])[:,None], axis=0)) < .075
                   for g in groups):
                continue
            # Interleave each family's spatial stations; both halves must independently pin a compatible lens.
            halves = [[], []]
            for g in groups:
                g = g[np.argsort(mid[g] @ lines[g[0],:2])]
                halves[0].extend(g[::2]); halves[1].extend(g[1::2])
            variants = [least_squares(residual, p, args=(g,), loss='soft_l1', f_scale=1.1, max_nfev=30) for g in halves]
            if any(not q.success or np.linalg.matrix_rank(q.jac) < 5 or abs(q.x[3]-p[3])>.09 or abs(q.x[4]-p[4])>.04
                   or np.median(np.abs(residual(q.x, halves[1-i])))>2.5 for i,q in enumerate(variants)):
                continue
            sing = np.linalg.svd(sol.jac, compute_uv=False)
            if sing[-1] < .005*sing[0] or np.sqrt(np.mean(residual(p,use)**2)) > 2.4:
                continue
            quality = float(np.sum(length[use]*np.maximum(0, 1-np.abs(residual(p,use))/(w*.003))))
            native_k = np.diag([w,w,1.]) @ k
            native_k[:2,2] += center
            # For a normal listing photo one recovered family must be near the image vertical.
            vp = unpack(p)[1]
            vertical = np.argmax(np.abs(vp[:,1]) / np.maximum(1e-8,np.linalg.norm(vp[:,:2],axis=1)))
            if abs(vp[vertical,0]) > .35*abs(vp[vertical,1]) or abs(vp[vertical,2])*.75 > abs(vp[vertical,1]):
                continue
            data = dict(method='photo-only Manhattan VPs; square pixels, fixed horizontal center, zero distortion',
                        intrinsics=native_k.tolist(), family_counts=list(map(len,groups)),
                        rms_px=float(np.sqrt(np.mean(residual(p,use)**2))),
                        split_focal_px=[float(w*np.exp(q.x[3])) for q in variants],
                        split_cy_px=[float(h/2+w*q.x[4]) for q in variants],
                        line_condition=float(sing[0]/sing[-1]),
                        segments=(s[use]*w+center).tolist(),
                        axes=[1 if a==vertical else 0 for a in axis[use]])
            fits.append((quality,data,p))
    if not fits:
        raise ValueError('Photo lines do not independently constrain a stable lens and vertical center')
    quality, data, p = max(fits, key=lambda v: v[0])
    if any(q>=.92*quality and (abs(other[3]-p[3])>.12 or abs(other[4]-p[4])>.06) for q,_,other in fits):
        raise ValueError('Competing straight-line calibrations disagree')
    return np.asarray(data['intrinsics']), data


def calibrate(gray, mask=None):
    from camera_training_sources import source_lines
    if mask is None:
        mask = np.ones_like(gray)
    return fit_lens(source_lines(gray, mask), gray.shape[::-1])
