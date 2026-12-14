"""Fail-closed native-raster listing alignment predicates."""
import math
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'pipeline'))
from measure_landmarks import measure


def assess(model_edges, photo_edges, model_mask, photo_mask, landmarks):
    """Both edge directions must pass; a missing measurement is not a pass."""
    h, w = model_edges.shape
    if photo_edges.shape != (h, w):
        raise ValueError('Edge maps must share the same raster')
    edges = {}
    for name, a, b in [('render_to_photo', model_edges, photo_edges),
                       ('photo_to_render', photo_edges, model_edges)]:
        a, b = a.astype(bool), b.astype(bool)
        if a.any() and b.any():
            distances = cv2.distanceTransform((~b).astype('uint8'), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)[a]
            edges[name] = [float(np.percentile(distances, q)) / w for q in (50, 90)]
    median, p90 = [max(v[i] for v in edges.values()) if len(edges) == 2 else None for i in range(2)]
    iou = None
    if model_mask is not None and photo_mask is not None:
        if model_mask.shape != (h, w) or photo_mask.shape != (h, w):
            raise ValueError('Silhouettes must share the same native raster')
        a, b = model_mask.astype(bool), photo_mask.astype(bool)
        if a.any() and b.any() and not a.all() and not b.all():
            iou = float((a & b).sum() / (a | b).sum())
    checks = {'median': median is not None and median < .01,
              'p90': p90 is not None and p90 < .025,
              'silhouette': iou is not None and iou > .90,
              'landmarks': len(landmarks) >= 3 and all(
                  d is not None and math.isfinite(d) and 0 <= d < .015*w for d in landmarks.values())}
    return dict(passed=all(checks.values()), checks=checks, median_width_fraction=median,
                p90_width_fraction=p90, edge_directions=edges, silhouette_iou=iou,
                landmark_errors_px=landmarks, landmark_errors_width_fraction={
                    key: d/w if d is not None else None for key, d in landmarks.items()})


def rendered_landmarks(model, controls):
    """Search the frozen render for independent junctions, not its projected coordinates."""
    gray = np.asarray(model.convert('L'))
    out = {}
    used = []
    for point in controls:
        if point.get('role') != 'holdout':
            continue
        id = point['id']
        out[id] = None
        try:
            observed = point['observed_px']
            # A fixed native-pixel search radius; no global nearest-edge match.
            found = measure(gray, point['projected_px'], point['angles'], radius=max(8, round(gray.shape[1]*.015)))
            pixel = found['pixel']
            # Different IDs cannot all claim the same rendered junction.
            if any(math.dist(pixel, other) < 3 for other in used):
                continue
            used.append(pixel)
            out[id] = math.dist(observed, pixel)
        except (KeyError, TypeError, ValueError, cv2.error):
            pass
    return out


def edge_map(image, mask=None):
    gray = np.asarray(image.convert('L'))
    detected = cv2.createLineSegmentDetector().detect(gray)[0]
    edges = np.zeros(gray.shape, np.uint8)
    for ax, ay, bx, by in [] if detected is None else detected.reshape(-1, 4):
        if math.hypot(bx-ax, by-ay) >= gray.shape[1]*.045:
            cv2.line(edges, (round(ax), round(ay)), (round(bx), round(by)), 1)
    edges = edges.astype(bool)
    if mask is not None:
        # Retain outer roof/eave edges at the segmentation boundary.
        edges &= cv2.dilate(mask.astype('uint8'), np.ones((5, 5), np.uint8)).astype(bool)
    return edges
