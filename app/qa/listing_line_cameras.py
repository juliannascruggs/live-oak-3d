"""Bind native listing line/landmark measurements to the camera solver."""
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'pipeline'))
from line_camera import detect_segments, solve
from measure_landmarks import measure


def solve_listing(root, photos, recipes, only=None):
    inventory = {p['id']: p for p in photos}
    if recipes.keys() - inventory.keys():
        raise ValueError(f'Unknown listing IDs: {sorted(recipes.keys() - inventory.keys())}')
    results = {}
    for id, recipe in recipes.items():
        if only and id not in only:
            continue
        row = results[id] = {'status': 'UNVERIFIED', 'validated': False, 'sha256': inventory[id]['sha256']}
        try:
            if recipe['sha256'] != row['sha256']:
                raise ValueError('Line and junction annotations refer to different photo bytes')
            gray = cv2.imread(str(root / inventory[id]['file']), cv2.IMREAD_GRAYSCALE)
            if gray is None:
                raise ValueError('Photo cannot be decoded')
            segments = detect_segments(gray, recipe['lines'])
            row['measured_lines'] = [dict(id=hint['id'], axis=axis, segment=segment)
                                     for hint, (axis, segment) in zip(recipe['lines'], segments)]
            picks = row['measured_junctions'] = []
            for role in ('anchors', 'holdouts'):
                for feature in recipe[role]:
                    try:
                        got = measure(gray, feature['seed'], feature['angles'], feature.get('radius', 12))
                    except ValueError as exc:
                        raise ValueError(f"{role}: {feature['id']}: {exc}") from exc
                    picks.append(dict(id=feature['id'], role=role, world=feature['world'], angles=feature['angles'], **got))
            a = [p for p in picks if p['role'] == 'anchors']
            b = [p for p in picks if p['role'] == 'holdouts']
            row.update(solve(gray.shape[::-1], segments, [p['world'] for p in a], [p['pixel'] for p in a],
                             recipe['eye_hint'], [p['world'] for p in b], [p['pixel'] for p in b]))
            for control, p in zip(row['controls'], b):
                control.update(id=p['id'], observed_px=p['pixel'], angles=p['angles'])
            if not row['validated']:
                row['reason'] = 'Line, anchor or held-out reprojection exceeds the pixel limits'
        except ValueError as exc:
            row['reason'] = str(exc)
    return results
