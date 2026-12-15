"""Geometry for a frozen shared reconstruction (OpenCV cameras, corner-origin raster)."""
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


def native_intrinsics(k, native_to_input, *, square_pixels=False):
    native = np.linalg.solve(native_to_input, k)
    if square_pixels:
        # Both FOV axes are learned, noisy estimates. Pool in log-pixel units
        # after undoing the exact per-axis resize, not in padded tensor pixels.
        fx, fy = native[0,0], native[1,1]
        if not np.isfinite(native).all() or min(fx, fy) <= 0:
            raise ValueError('Invalid focal prediction')
        native[0,0] = native[1,1] = np.exp((np.log(fx) + np.log(fy)) / 2)
    return native


def depth_xyz(px, depth, k, ext):
    xyz = np.linalg.solve(k, np.c_[px,np.ones(len(px))].T).T * depth[:,None]
    return (xyz-ext[:,3]) @ ext[:,:3]


def place_camera(ext, scale, rot, shift):
    return scale * (-ext[:,:3].T @ ext[:,3]) @ rot.T + shift, ext[:,:3] @ rot.T


def _fit(a,b):
    x,y = a-a.mean(0), b-b.mean(0)
    u,s,v = np.linalg.svd(y.T @ x)
    if s[2] < .007*s[0] or s[0] <= 0:
        raise ValueError('Supports do not span 3D')
    d = np.array([1,1,np.linalg.det(u@v)])
    r = (u*d)@v
    scale = (s@d)/np.sum(x*x)
    return scale,r,b.mean(0)-scale*a.mean(0)@r.T


def register(a,b,view,threshold, trials=2400, *, min_views=3):
    """Fit a proper Sim(3); guard against a single camera winning consensus."""
    if min_views not in (2,3):
        raise ValueError('Joint registration requires two or three views')
    a,b,view = np.asarray(a),np.asarray(b),np.asarray(view)
    groups,counts = np.unique(view,return_counts=True)
    sets = [np.flatnonzero(view==g) for g in groups[counts>=8]]
    if len(sets)<min_views:
        raise ValueError(f'Fewer than {min_views} supported views for joint registration')
    rng = np.random.default_rng(321)
    best = None
    for _ in range(trials):
        selected = rng.choice(len(sets),min_views,replace=False)
        pick = [rng.choice(sets[i],6//min_views,replace=False) for i in selected]
        idx = np.ravel(pick)
        try:
            s,r,t = _fit(a[idx],b[idx])
        except ValueError:
            continue
        resid = np.linalg.norm(s*a@r.T+t-b,axis=1)
        inside = resid < threshold
        per = np.array([inside[g].sum() for g in sets])
        # Cap per-view votes so one densely sampled wall cannot dominate.
        rank = (np.minimum(per,100).sum(),np.count_nonzero(per>=8),-np.median(resid[inside]) if inside.any() else -np.inf)
        if rank[1]>=min_views and (best is None or rank > best[0]):
            best = rank,s,r,t,per
    if best is None:
        raise ValueError(f'No joint Sim(3) consensus across {min_views} views')
    _,s,r,t,per = best
    for _ in range(3):
        dist = np.linalg.norm(s*a@r.T+t-b,axis=1)
        sets_with_inliers = [g[dist[g]<threshold] for g in sets if (dist[g]<threshold).sum()>=8]
        if len(sets_with_inliers) < min_views:
            raise ValueError('Joint consensus lost during refinement')
        idx = np.concatenate(sets_with_inliers)
        _fit(a[idx], b[idx])
        _, rev, ct = np.unique(view[idx],return_inverse=True,return_counts=True)
        weight = np.sqrt(np.minimum(ct[rev],100)/ct[rev])
        x0 = np.r_[np.log(s),Rotation.from_matrix(r).as_rotvec(),t]
        def fun(q):
            return ((np.exp(q[0])*a[idx] @ Rotation.from_rotvec(q[1:4]).as_matrix().T + q[4:] - b[idx])*weight[:,None]).ravel()
        q = least_squares(fun,x0,loss='soft_l1',f_scale=threshold*.35,max_nfev=35).x
        s,r,t = np.exp(q[0]),Rotation.from_rotvec(q[1:4]).as_matrix(),q[4:]
    dist = np.linalg.norm(s*a@r.T+t-b,axis=1)
    ok = np.zeros(len(a),bool)
    for g in sets:
        hits = g[dist[g]<threshold]
        if len(hits)>=8:
            ok[hits] = True
    if len(np.unique(view[ok]))<min_views:
        raise ValueError('Joint consensus lost during refinement')
    _fit(a[ok],b[ok])
    return s,r,t,ok
