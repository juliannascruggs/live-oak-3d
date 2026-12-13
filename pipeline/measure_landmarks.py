"""Measure named architectural junctions from native-image line support.

A seed identifies which junction to look near; it is not a measured coordinate.
Two line directions (degrees, x right/y down) identify the physical edges.
"""
import cv2
import numpy as np


def intersection(lines):
    uv = np.array([q[0] for q in lines])
    if abs(np.linalg.det(uv)) < .27:
        raise ValueError('Edges are not sufficiently transverse')
    return np.linalg.solve(uv, [q[1] for q in lines])


def measure(gray, seed, angles, radius=18):
    h, w = gray.shape
    x, y = map(int, seed)
    x0, y0 = max(0,x-radius*3), max(0,y-radius*3)
    region = gray[y0:min(h,y+radius*3+1),x0:min(w,x+radius*3+1)]
    detected = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(region)[0]
    if detected is None:
        raise ValueError('No native-image line support')
    segments = detected.reshape(-1,2,2) + [x0,y0]
    candidates = [[], []]
    for segment in segments:
        direction = segment[1]-segment[0]
        length = np.linalg.norm(direction)
        if length < 9:
            continue
        direction /= length
        angle = np.degrees(np.arctan2(direction[1], direction[0]))
        normal = np.array([-direction[1],direction[0]])
        offset = normal @ segment[0]
        if abs(normal @ seed - offset) > radius:
            continue
        for group, wanted in zip(candidates, angles):
            if abs((angle-wanted+90)%180-90) <= 16:
                group.append((normal,offset,segment,length))
    choices = []
    for a in candidates[0]:
        for b in candidates[1]:
            try:
                pt = intersection((a,b))
            except ValueError:
                continue
            distance = np.linalg.norm(pt-seed)
            # At a T-junction one edge can continue through the junction. In
            # that case constrain extrapolation, not distance to its endpoints.
            gaps = []
            for _, _, segment, length in (a,b):
                station = (pt-segment[0]) @ (segment[1]-segment[0]) / length
                gaps.append(max(0., -station, station-length))
            if distance > radius or max(gaps) > max(9, radius*.65):
                continue
            score = sum(gaps) + distance*.35 - .035*(a[3]+b[3])
            choices.append((score, pt, a[2], b[2]))
    if not choices:
        raise ValueError('No supported transverse edge intersection near seed')
    _, point, a, b = min(choices,key=lambda v:v[0])
    return {'pixel':point.tolist(), 'segments':[a.tolist(),b.tolist()]}
