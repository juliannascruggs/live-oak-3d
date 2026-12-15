"""Estimate residual, centered radial bend from native photo edge traces only.

k_width uses the native width as focal scale, so the estimate is independent
of focal length. A crop/Upright export may violate this limited model.
"""
import cv2
import numpy as np
from scipy.optimize import minimize_scalar


def unbend(uv, size, k_width):
    uv = np.asarray(uv, dtype=np.float64)
    if not k_width:
        return uv.copy()
    w, h = size
    center = np.array([w,h])/2
    d = (uv-center)/w
    kd2 = k_width*np.sum(d*d, axis=-1, keepdims=True)
    s = np.ones_like(kd2)
    for _ in range(8):
        s -= (s+kd2*s**3-1)/(1+3*kd2*s**2)
    return center + w*d*s


def straight_errors(traces, size, k):
    result = []
    for trace in traces:
        v = unbend(trace, size, k)
        v -= v.mean(axis=0)
        n = np.linalg.svd(v, full_matrices=False)[2][-1]
        result.append(np.sqrt(np.mean((v @ n)**2)))
    return np.array(result)


def distinct(traces, size):
    """Collapse nearby parallel stripe edges and overlapping fragments."""
    w, h = size
    chosen, axes, offsets = [], [], []
    for i in sorted(range(len(traces)), key=lambda j: -np.linalg.norm(traces[j][-1] - traces[j][0])):
        track = traces[i]
        axis = track[-1] - track[0]
        length = np.linalg.norm(axis)
        if length < .12*w:
            continue
        axis /= length
        normal = axis[::-1]*[-1,1]
        midpoint = track.mean(axis=0)-np.array([w,h])/2
        offset = midpoint @ normal
        if abs(offset)<.07*w or any(abs(a@axis)>.995 and abs(o - np.sign(a@axis)*offset)<.025*w
                                     for a,o in zip(axes,offsets)):
            continue
        chosen.append(i); axes.append(axis); offsets.append(offset)
    return chosen, np.asarray(axes), np.asarray(offsets)


def fit_distortion(traces, size):
    indices, axes, offsets = distinct(traces, size)
    if len(indices) < 8 or np.linalg.svd(axes,compute_uv=False)[-1] < 1.2:
        raise ValueError('Need eight spatially distinct off-axis traces in multiple directions')
    # Interleave by lever arm, not by measured bend or camera alignment.
    oriented = (np.arctan2(axes[:,1],axes[:,0])+np.pi/8)%np.pi
    order = np.lexsort((np.abs(offsets), np.floor(oriented/(np.pi/4))))
    fit = [indices[i] for i in order[::2]]
    held = [indices[i] for i in order[1::2]]
    w,h = size
    # Keep the one-coefficient map monotonic well beyond the native frame.
    bound = min(.45, .25 / ((.65)**2+(.65*h/w)**2))

    def solve(ids):
        def loss(k):
            r = straight_errors([traces[i] for i in ids],size,k)
            return np.mean(np.sqrt(.3**2+r*r))
        return float(minimize_scalar(loss,bounds=(-bound,bound),method='bounded',options={'xatol':.0001}).x)

    k = solve(fit)
    other = solve(held)  # an independent diagnostic; never used to refit the primary coefficient
    train0 = straight_errors([traces[i] for i in fit],size,0.)
    train = straight_errors([traces[i] for i in fit],size,k)
    base = straight_errors([traces[i] for i in held],size,0.)
    test = straight_errors([traces[i] for i in held],size,k)
    improvement = float(np.median(base-test))
    accepted = bool(improvement >= .15 and np.median(train0-train) >= .15
                    and abs(other-k) <= max(.035,.30*abs(k)) and abs(k)<.95*bound
                    and np.count_nonzero(test<base) >= .65*len(held))
    return dict(k_width=k if accepted else 0., proposed_k_width=k, held_split_k_width=other,
                fit_indices=fit, held_indices=held, held_improvement_px=improvement,
                held_pinhole_rms_px=base.tolist(), held_proposed_rms_px=test.tolist(),
                decision='held traces corroborate bend' if accepted else 'bend not corroborated')


def photo_traces(gray):
    """Trace long coherent subpixel image edges from LSD seeds, not the model.

    Reject nearby polarity switches/edge jumps; short fragments do not estimate
    curvature. These are candidate architectural edges, not named landmarks.
    """
    h,w = gray.shape
    g = cv2.GaussianBlur(gray.astype(np.float32),(5,5),.75)
    gx,gy = [cv2.Sobel(g,cv2.CV_32F,*d,ksize=3) for d in ((1,0),(0,1))]
    segments = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(gray)[0]
    if segments is None:
        return [], []
    lines = segments.reshape(-1,2,2)
    traces = []
    for a,b in lines:
        length = np.linalg.norm(b-a)
        if length < .13*w:
            continue
        normal = (b-a)[::-1]*[-1,1]/length
        offsets = np.arange(-4.,4.01,.5)
        along = a+(b-a)*np.linspace(.04,.96,64)[:,None]
        grid = (along[:,None]+offsets[None,:,None]*normal).astype('float32')
        if np.any(grid<=1) or np.any(grid >= np.array([w-2,h-2])):
            continue
        signal = sum(c*cv2.remap(d, grid[:,:,0], grid[:,:,1], cv2.INTER_LINEAR)
                     for c,d in zip(normal,(gx,gy)))
        signal *= np.sign(np.median(signal[:,len(offsets)//2]))
        best = np.argmax(signal,axis=1)
        rows = np.arange(len(best))
        if np.any((best==0)|(best==len(offsets)-1)) or np.any(np.abs(np.diff(best))>2):
            continue
        if np.percentile(signal[rows,best],10) < 16:
            continue
        a0,b0,c0 = (signal[rows,best+i] for i in (-1,0,1))
        shift = np.divide(a0-c0,2*(a0-2*b0+c0),out=np.zeros_like(b0),where=(a0-2*b0+c0)<-1e-6)
        trace = along + (offsets[best] + .5*shift)[:,None]*normal
        if straight_errors([trace],(w,h),0.)[0] <= 1.6:
            traces.append(trace)
    return traces, lines
