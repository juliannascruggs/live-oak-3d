"""Surface support checks in the registered architectural frame (Y up, feet)."""
from dataclasses import dataclass
import numpy as np


@dataclass
class Plane:
    axis: int
    offset: float
    ids: np.ndarray
    spread: float

    def report(self):
        return dict(axis='XYZ'[self.axis], offset_ft=self.offset, count=len(self.ids), spread_ft=self.spread)


def planes(points, minimum=16):
    """Find repeated, 2D-spread Manhattan plane support, not mesh IDs or SVD rank.

    Uses a narrow station histogram on each axis. A crossing stripe on the
    dominant wall cannot qualify as a second surface: remove already assigned
    support before testing another plane's two-dimensional spread.
    """
    points = np.asarray(points, float)
    proposals = []
    tol = .045
    for axis in range(3):
        station = points[:,axis]
        for phase in (0, tol):
            bucket = np.floor((station+phase)/(2*tol)).astype(int)
            bins, counts = np.unique(bucket, return_counts=True)
            for key in bins[counts >= minimum]:
                offset = np.median(station[bucket==key])
                ids = np.flatnonzero(np.abs(station-offset) <= tol)
                if len(ids) >= minimum:
                    proposals.append((axis, float(offset), ids))
    used = np.zeros(len(points), bool)
    result = []
    for axis, offset, ids in sorted(proposals,key=lambda t: -len(t[2])):
        ids = ids[~used[ids]]
        if len(ids) < minimum:
            continue
        along = points[ids][:, [i for i in range(3) if i!=axis]]
        s = np.linalg.svd(along - np.median(along,axis=0), full_matrices=False)[2]
        q = np.percentile(along @ s.T, [10,90],axis=0)
        spread = float(np.min(q[1]-q[0]))
        if spread < .40:
            continue
        result.append(Plane(axis, offset, ids, spread))
        used[ids] = True
    return result


def supported(points, image, size, minimum):
    """Require material inlier support and photo spread on nonparallel surfaces."""
    groups = planes(points, max(12, int(np.ceil(minimum*.08))))
    groups = [p for p in groups if len(p.ids) >= .06*len(points) and
              len(np.unique(np.floor(image[p.ids]/size*[12,8]),axis=0))>=3]
    return groups if len({p.axis for p in groups}) >= 2 else []
