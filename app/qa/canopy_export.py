"""Verify actual tree mesh clearance and trunk anchors in before/after GLBs.

uv run --with numpy python app/qa/canopy_export.py OLD.glb NEW.glb
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np


def read_trees(path):
    raw = Path(path).read_bytes()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+size]); binary = raw[28+size:]
    nodes = doc['nodes']
    def visit(i, matrix, tree=None):
        n = nodes[i]
        x,y,z,w = n.get('rotation', [0,0,0,1])
        r = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                      [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                      [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
        local = np.eye(4); local[:3,:3] = r*n.get('scale', [1,1,1]); local[:3,3] = n.get('translation', [0,0,0])
        world = matrix@local
        if 'renderTree' in n.get('extras', {}):
            tree = (world[:3,3]/.3048, [])
            trees.append(tree)
        if tree and 'mesh' in n:
            for p in doc['meshes'][n['mesh']]['primitives']:
                a = doc['accessors'][p['attributes']['POSITION']]; view = doc['bufferViews'][a['bufferView']]
                xyz = np.ndarray((a['count'],3), dtype='<f4', buffer=binary,
                                 offset=view.get('byteOffset',0)+a.get('byteOffset',0), strides=(view.get('byteStride',12),4))
                tree[1].append((xyz@world[:3,:3].T+world[:3,3])/.3048)
        for child in n.get('children', []):
            visit(child,world,tree)
    trees = []
    for i in doc['scenes'][doc.get('scene',0)]['nodes']:
        visit(i,np.eye(4))
    return [(a,np.concatenate(parts)) for a,parts in trees]


def main(before, after):
    from subprocess import check_output
    app = Path(__file__).resolve().parents[1]
    points = np.array(json.loads(check_output(['node','--input-type=module','-e',
        f'import p from {json.dumps((app/"plan-data.js").as_uri())}; console.log(JSON.stringify(p.floors.flatMap(f=>f.outline)))'])))
    old, new = read_trees(before), read_trees(after)
    assert len(old) == len(new) == 5
    failed_before = 0
    # Independent readback: use all point-pair support lines, not the export's fit helper.
    directions = (points[:,None]-points).reshape(-1,2)[:,::-1]*[1,-1]
    lengths = np.linalg.norm(directions,axis=1); directions = directions[lengths>1e-6]/lengths[lengths>1e-6,None]
    support = (points@directions.T).max(axis=0)
    for (a,p),(b,q) in zip(old,new):
        np.testing.assert_allclose(a,b,atol=1e-5)
        gap = lambda v: ((v[:,[0,2]]@directions.T).min(axis=0)-support).max()
        g0,g1 = gap(p),gap(q)
        failed_before += g0 <= 0
        assert g1 > .01, (b,g0,g1)
        print(f'anchor ({b[0]:.2f}, {b[2]:.2f}) clearance {g0:.3f} → {g1:.3f} ft')
    assert failed_before, 'Baseline did not reproduce canopy intrusion risk'


if __name__ == '__main__':
    main(*sys.argv[1:])
