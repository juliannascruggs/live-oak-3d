"""Photo-only segmentation and model-only edge inventory for camera proposals."""
from pathlib import Path
import re

import cv2
import numpy as np
from scipy.spatial import cKDTree

from camera_training import look, pixels, room_seeds, semantic_mask


class Segmenter:
    def __init__(self, weights):
        import onnxruntime as ort
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(weights), sess_options=options, providers=['CPUExecutionProvider'])

    def labels(self, image):
        x = cv2.resize(image, (512,512), interpolation=cv2.INTER_AREA).astype(np.float32)/255
        x = ((x-np.array([.485,.456,.406], np.float32))/np.array([.229,.224,.225], np.float32)).transpose(2,0,1)[None]
        logits, = self.session.run(None, {self.session.get_inputs()[0].name:x})
        return cv2.resize(logits[0].argmax(axis=0).astype(np.uint8), image.shape[1::-1], interpolation=cv2.INTER_NEAREST)


def world_edges(glb):
    import trimesh
    scene = trimesh.load_scene(Path(glb), process=False)
    lines = []
    vertices = []
    for name in scene.graph.nodes_geometry:
        labels = [name]
        parents = scene.graph.transforms.parents
        while labels[-1] in parents:
            labels.append(parents[labels[-1]])
        if not any(re.match(r'^(ground|upper|roof)(?:[._-]|$)', n.lower()) for n in labels):
            continue
        mat, key = scene.graph[name]
        mesh = scene.geometry[key].copy()
        mesh.apply_transform(mat)
        mesh.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=5)
        v = mesh.vertices/.3048
        vertices.append(v)
        # Exclude triangulation diagonals of flat surfaces; keep creases and actual mesh boundaries.
        pairs = mesh.face_adjacency_edges[mesh.face_adjacency_angles > np.radians(27)]
        counts = np.bincount(mesh.edges_unique_inverse)
        edges = v[np.concatenate([pairs,mesh.edges_unique[counts==1]])]
        keep = np.linalg.norm(edges[:,0]-edges[:,1],axis=1)>.70
        lines.extend(edges[keep])
    if not lines:
        raise ValueError('No structural edges in baked GLB')
    edges = np.array(lines)
    length = np.linalg.norm(edges[:,1]-edges[:,0],axis=1)
    return edges[np.argsort(-length)[:2200]], np.concatenate(vertices)


def source_lines(gray, mask):
    detected = cv2.createLineSegmentDetector().detect(gray)[0]
    if detected is None:
        return np.empty((0,2,2))
    h,w = gray.shape
    lines = detected.reshape(-1,2,2)
    lengths = np.linalg.norm(lines[:,1]-lines[:,0],axis=1)
    valid = lengths >= .038*w
    if mask.any():
        near = cv2.dilate(mask.astype(np.uint8), np.ones((9,9),np.uint8))
        xx,yy = lines.mean(axis=1).astype(int).T
        valid &= near[np.clip(yy,0,h-1),np.clip(xx,0,w-1)] > 0
    ids = np.where(valid)[0]
    return lines[ids[np.argsort(-lengths[ids])[:65]]]


def exterior_seeds(vertices):
    lower,upper = vertices.min(axis=0),vertices.max(axis=0)
    x,_,z = (lower+upper)/2
    radius = (upper-lower)/2
    for yaw in np.arange(0,2*np.pi,np.pi/8):
        dx,dz = np.cos(yaw),np.sin(yaw)
        for gap in (16,35,57):
            eye = np.array([x+dx*(radius[0]+gap), min(0,lower[1])+5., z+dz*(radius[2]+gap)])
            for focal in (.48,.84,1.40):
                yield look(eye,[x,(lower[1]+upper[1])*.45,z],focal)


def interior_seeds(floors, legacy=False):
    for f in floors:
        y = f.get('z',f.get('y',0))
        for room in f['rooms']:
            poly = np.asarray(room['poly']).copy()
            if not legacy:
                poly[:,1] *= -1
            yield from room_seeds(poly,y,1)


class Matcher:
    """Propose segment correspondences; never supplies verification landmarks."""
    def __init__(self, photo_lines, size):
        self.src = np.asarray(photo_lines)
        self.w,self.h = size
        self.center = self.src.mean(axis=1)
        d = self.src[:,1]-self.src[:,0]
        self.length = np.linalg.norm(d,axis=1)
        self.u = d/self.length[:,None]
        # Orientation is handled separately below; use samples to support partial edge overlap.
        samples = (self.src[:,0,None] + np.linspace(0,1,5)[None,:,None]*d[:,None]).reshape(-1,2)
        self.tree = cKDTree(samples)

    def match(self, q, world, limit=.06):
        px,depth = pixels(q,(self.w,self.h),world)
        good = (depth>.2).all(axis=1) & np.all(np.abs(px-[self.w/2,self.h/2]).max(axis=1) < self.w*1.5,axis=1)
        ids = np.where(good)[0]
        px = px[good]
        if not len(ids):
            return [], 0.
        d = px[:,1]-px[:,0]
        lengths = np.linalg.norm(d,axis=1)
        axis = d/np.maximum(lengths[:,None],1e-9)
        m = px.mean(axis=1)
        distance, near = self.tree.query(np.vstack([m,px[:,0],px[:,1]]),k=3)
        near = (near//5).reshape(3,len(ids),3).transpose(1,0,2).reshape(len(ids),9)
        u = self.u[near]
        rel = self.center[near]-m[:,None]
        error = np.abs(rel[...,0]*axis[:,None,1] - rel[...,1]*axis[:,None,0])
        direction = np.abs((u*axis[:,None]).sum(axis=-1))
        station = np.abs((rel*axis[:,None]).sum(axis=-1))
        overlap = (lengths[:,None]+self.length[near])/2-station
        score = error/self.w + .23*(1-direction) + np.maximum(0,.30*self.length[near]-overlap)/self.w
        score[(direction < .92)|(lengths[:,None]<.035*self.w)|(error>limit*self.w)] = np.inf
        j = score.argmin(axis=1)
        best = sorted(zip(score[np.arange(len(ids)),j],ids,near[np.arange(len(ids)),j]))
        used = set(); matches = []; value = 0.
        for cost, i, k in best:
            if not np.isfinite(cost) or k in used:
                continue
            used.add(k); matches.append((i,k))
            value += np.exp(-cost*65)*min(self.length[k]/self.w,.3)
        return matches, float(value)


def mask_for(labels, kind):
    mask = semantic_mask(labels,kind).astype(np.uint8)
    # Seal only tiny segmentation holes, not visible furniture or adjacent sky.
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)).astype(bool)
