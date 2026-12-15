"""Photo-only residual lens estimates, frozen camera checks, and native receipts."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from listing_bake_audit import listing_inventory
from photo_crosscheck import ROOT, digest
from photo_lens import fit_lens
from photo_lineup import measure
from photo_plumb import fit_distortion, photo_traces, unbend
from camera_solve import exif_intrinsics, solve_camera

# Predeclare disjoint feature groups. Never recycle a failed holdout into fitting.
SPLITS = {
    'P11': [0, 1, 2, 3],  # entire first upper sash withheld
    'P16': [6, 7, 8, 9],  # entire upper sash withheld; entry and fireplace fit
    'P29': [0, 5, 6],     # parapet/end sash and separate Bouldin sash
    'P42': [2, 3, 9],     # carport corner and end sash
}


def native_project(camera, points, size, k_width):
    k = camera.matrix
    d = np.array([k_width*(k[0,0]/size[0])**2,0.,0.,0.])
    px = cv2.projectPoints(np.array(points), camera.rotation, camera.translation, k, d)[0][:,0]
    return px, camera.project(points)[1]


def solve_pose(rows, size, k, lens):
    fit = [r for r in rows if r['role']=='fit' and 'pixel' in r]
    held = [r for r in rows if r['role']=='holdout']
    if len(fit)<6 or len(held)<3 or any('pixel' not in r for r in held):
        raise ValueError('Insufficient separate measured fit and held-out junctions')
    if k and not np.allclose(lens[:2,2], np.asarray(size)/2):
        raise ValueError('Radial and pinhole centers disagree; cannot use the current native renderer')
    uv = unbend([r['pixel'] for r in fit],size,k)
    cam = solve_camera([r['world'] for r in fit],uv,size,5,matrix=lens)
    R = cv2.Rodrigues(cam.rotation)[0]
    # This pilot is restricted to street-level photos. The permit's lowest
    # reported grade here is -29.5 in relative to first finished floor.
    physical = bool(-29.5/12 < cam.eye[1] < 10 and R[1,1] < -.65)
    obs = []
    for r, px, depth in zip(rows,*native_project(cam,[r['world'] for r in rows],size,k),strict=True):
        if 'pixel' not in r:
            continue
        delta = px - r['pixel']
        # Signed change at constant camera depth: diagnostic, not a world-space
        # measurement or an inferred change to height.
        effective_inches = delta * depth * 12 / lens[0,0]
        obs.append(dict(id=r['id'], role=r['role'], angles=r['angles'], observed_px=r['pixel'],
                        projected_px=px.tolist(), signed_residual_px=delta.tolist(), depth_ft=float(depth),
                        local_image_plane_residual_in=effective_inches.tolist(),
                        error_px=float(np.linalg.norm(delta))))
    errors = [r['error_px'] for r in obs if r['role']=='holdout']
    return dict(validated=bool(physical and all(r['depth_ft']>0 for r in obs) and max(errors)<=5),
                physical=physical,intrinsics=cam.matrix.tolist(),rotation=cam.rotation.tolist(),
                eye_ft=cam.eye.tolist(),controls=obs,fit_rms_px=cam.rms_px,held_max_px=max(errors),
                radial_k1=float(k*(lens[0,0]/size[0])**2))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('glb',type=Path)
    ap.add_argument('out',type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    glb_hash = digest(args.glb)
    recipes = json.loads((ROOT/'pipeline/cameras/liveoak-render-holdouts.json').read_text())
    inventory = [p for p in listing_inventory() if p['type']=='exterior']
    results, candidates = {}, {}
    for p in inventory:
        id_ = p['id']
        entry = candidates[id_] = dict(model_sha256=glb_hash,candidates=[])
        path = ROOT/p['file']
        with Image.open(path) as im:
            size = im.size
            gray = np.asarray(im.convert('L'))
            tags = im.getexif()
            exif = exif_intrinsics(size,tags,tags.get_ifd(34665),im.info.get('xmp'))
        trace, lines = photo_traces(gray)
        r = results[id_] = dict(photo_sha256=p['sha256'],size_px=size,exif=exif,
                                 traces=[v.tolist() for v in trace])
        try:
            r['bend'] = fit_distortion(trace,size)
        except ValueError as e:
            r['bend'] = dict(k_width=0.,decision=str(e))
        k = r['bend']['k_width']
        if id_ not in SPLITS:
            entry['reason'] = 'No disjoint recipe with six fit and three independent architectural junctions'
            continue
        spec = recipes[id_]
        if spec['sha256']!=p['sha256']:
            raise ValueError(f'{id_}: photo bytes differ from junction recipe')
        rows = r['measurements'] = []
        for i, feature in enumerate(spec['holdouts']):
            row = dict(feature,role='holdout' if i in SPLITS[id_] else 'fit')
            try:
                row.update(measure(gray,row['seed'],row['angles'],row.get('radius',12)))
            except ValueError as e:
                row['miss'] = str(e)
            rows.append(row)
        for label,coef in [('pinhole',0.),('photo_plumb',k)]:
            if label=='photo_plumb' and not k:
                r[label] = dict(reason='No corroborated nonzero bend; do not force a correction')
                continue
            try:
                lens = exif['matrix']
                if lens is None:
                    lens, r[f'{label}_lens'] = fit_lens(unbend(lines,size,coef),size)
                elif coef and abs(coef*(lens[0][0]/size[0])**2)>.2:
                    raise ValueError('Distortion outside existing strict renderer contract')
                row = r[label] = solve_pose(rows,size,coef,np.asarray(lens))
                if abs(row['radial_k1'])>.2:
                    raise ValueError('Distortion outside existing strict renderer contract')
                # Use only the ex-ante photo-selected lens in the release candidate.
                # The other branch is a paired measurement, not a second try at the gate.
                if row['validated'] and ((label=='photo_plumb') == bool(k)):
                    entry['candidates'].append(dict(row,sha256=p['sha256'],size_px=list(size),
                                                    round=int(bool(coef)),status='VALIDATED'))
            except ValueError as e:
                r[label] = dict(reason=str(e))
        entry['reason'] = ('No frozen lens and plausible camera passed every 5 px holdout'
                           if not entry['candidates'] else 'Frozen camera passed; raster still unverified')
    for name, value in [('lens-results.json',results),('cameras.json',candidates)]:
        (args.out/name).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
