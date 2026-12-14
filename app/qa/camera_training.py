"""Camera proposal and criticism on frozen scene coordinates (feet, Y up)."""
import math

import cv2
import numpy as np
from scipy.optimize import least_squares


def intrinsics(q, size):
    w, h = size
    f = w * np.exp(q[6])
    return np.array([[f, 0, w/2], [0, f, h/2+q[7]*h], [0, 0, 1]])


def pixels(q, size, world):
    k = intrinsics(q, size)
    xyz = (np.asarray(world)-q[3:6]) @ cv2.Rodrigues(q[:3])[0].T
    xy = xyz[..., :2] / np.maximum(xyz[..., 2:], .03)
    radius2 = np.minimum((xy**2).sum(axis=-1, keepdims=True), 20)
    return xy*(1+q[8]*radius2)*k[0,0] + k[:2,2], xyz[..., 2]


def warp_maps(q, size):
    """Inverse mapping in locked native coordinates; same map for RGB and mask."""
    w, h = size
    k = intrinsics(q, size)
    y, x = np.mgrid[:h,:w].astype(np.float32)
    xy = np.stack([x,y], axis=-1)
    source = cv2.undistortPoints(xy.reshape(-1,1,2), k, np.array([q[8],0.,0.,0.]), P=k).reshape(h,w,2)
    return source[...,0], source[...,1]


def camera(q, size):
    return {'eye': q[3:6].tolist(), 'rotation': q[:3].tolist(), 'intrinsics': intrinsics(q,size).tolist(),
            'size': list(size), 'radial_k1': float(q[8])}


def refine(q, size, world_lines, photo_lines):
    """Refine on the fitting lines only; clipping fragments need not share endpoints."""
    w, h = size
    uv = np.asarray(photo_lines)
    centers = uv.mean(axis=1)
    tangents = uv[:,1]-uv[:,0]
    lengths = np.linalg.norm(tangents, axis=1)
    tangents /= np.maximum(lengths[:,None], 1e-8)
    normals = tangents[:,::-1] * [-1,1]
    world_lines = np.asarray(world_lines)
    samples = world_lines[:,0,None] + np.array([0., .5, 1.])[None,:,None]*(world_lines[:,1]-world_lines[:,0])[:,None]
    q = np.array(q,dtype=float)

    def residual(p):
        proj, depth = pixels(p, size, samples)
        d = proj - centers[:,None]
        perpendicular = np.einsum('ijk,ik->ij',d,normals)
        stations = np.einsum('ijk,ik->ij',d,tangents)
        low, high = stations.min(axis=1), stations.max(axis=1)
        # An observed subsegment should be covered by the projected full edge.
        extents = np.c_[np.maximum(low+lengths/2,0),np.maximum(lengths/2-high,0)]
        return np.r_[perpendicular.ravel(), extents.ravel()*.45, np.minimum(depth-.03,0).ravel()*w,
                     (p[6:] - q[6:])*[.6, .6, .6]]

    # Bound radial slope to remain positive over the raster for each proposal.
    low = np.r_[q[:3]-.65,q[3:6]-[12,2,12], np.log(.27), -.30, -.2]
    high = np.r_[q[:3]+.65,q[3:6]+[12,2,12], np.log(2.5), .30, .2]
    solution = least_squares(residual, np.clip(q,low+1e-6,high-1e-6), bounds=(low, high),
                             loss='soft_l1', f_scale=max(1.5,w*.003), max_nfev=75)
    return solution.x, float(np.sqrt(np.mean(residual(solution.x)[:3*len(uv)]**2)))


def criticize(q, size, holdouts):
    if not holdouts:
        return []
    projected, depth = pixels(q,size,[p['world'] for p in holdouts])
    rows = []
    for p, xy, z in zip(holdouts, projected, depth):
        measured = np.array(p['pixel'])
        dx, dy = xy - measured
        good = z > 0 and np.isfinite(xy).all()
        rows.append({'id':p['id'],'role':'holdout','world':list(map(float,p['world'])),
                     'observed_px':measured.tolist(),'projected_px':xy.tolist() if good else None,
                     'dx_px':float(dx) if good else None,'dy_px':float(dy) if good else None,
                     'error_px':float(np.hypot(dx,dy)) if good else None,'angles':p['angles']})
    return sorted(rows,key=lambda p: math.inf if p['error_px'] is None else p['error_px'],reverse=True)


def look(eye, target, focal=.64):
    forward = np.asarray(target,dtype=float)-eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward,[0,1,0]); right /= np.linalg.norm(right)
    down = np.cross(forward,right)
    return np.r_[cv2.Rodrigues(np.stack([right,down,forward]))[0].ravel(),eye,np.log(focal),0.,0.]


def room_seeds(poly, y, points_per_room=2):
    poly = np.asarray(poly,dtype=np.float32)
    if len(poly) < 3:
        return []
    lower, upper = poly.min(axis=0),poly.max(axis=0)
    grid = [lower+(upper-lower)*[a,b] for a in np.linspace(.08,.92,9) for b in np.linspace(.08,.92,9)]
    candidates = [(p, cv2.pointPolygonTest(poly, tuple(map(float,p)), True)) for p in grid]
    candidates = [(p,d) for p,d in candidates if d>.12]
    found = []
    while candidates and len(found)<points_per_room:
        p,_ = max(candidates,key=lambda v:min(v[1],*(np.linalg.norm(v[0]-other) for other in found)) if found else v[1])
        found.append(p)
        candidates = [(a,d) for a,d in candidates if np.linalg.norm(a-p)>.8]
    return [look(np.array([x,y+height,z]),[x+np.cos(angle),y+height-.025,z+np.sin(angle)],f)
            for x,z in found for angle in np.arange(0,2*np.pi,np.pi/4)
            for height,f in ((4.7,.63),(5.4,.42))]


def semantic_mask(labels, kind):
    """ADE20K classes; conservatively omit furnishings, trees, sky and terrain."""
    ids = [0,1,8,14,25,58] if kind == 'exterior' else [0,3,5,8,14,53,58,59]
    return np.isin(labels,ids)
