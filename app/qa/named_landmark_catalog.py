"""Extract named model junctions in scene feet, without reading listing pixels."""
from itertools import product
import json
import math
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation

from camera_training import look, pixels


def catalog(path):
    with path.open('rb') as f:
        if f.read(4)!=b'glTF':
            raise ValueError('Expected binary glTF design export')
        f.read(8)
        length, kind = struct.unpack('<I4s',f.read(8))
        if kind != b'JSON':
            raise ValueError('Expected GLB JSON header')
        gltf = json.loads(f.read(length))
    nodes = gltf['nodes']
    out = {}

    def transform(index):
        node = nodes[index]
        if 'matrix' in node:
            return np.array(node['matrix']).reshape(4,4).T
        m = np.eye(4)
        m[:3,:3] = Rotation.from_quat(node.get('rotation',[0,0,0,1])).as_matrix()*node.get('scale',[1,1,1])
        m[:3,3] = node.get('translation',[0,0,0])
        return m

    def xyz(m,p):
        return ((m @ [*p,1])[:3]/.3048).round(5).tolist()

    def add(key,label,m,p,axes,source,level,group,side=None):
        world = xyz(m,p)
        d = (m[:3,:3] @ np.eye(3)[list(axes)].T).T/.3048
        out[key] = dict(label=label,world=world,directions=d.round(5).tolist(),source=source,level=level,
                        group=group,normal=None if side is None else (m[:3,:3] @ side/.3048).round(5).tolist())

    def bounds(index):
        access = [gltf['accessors'][p['attributes']['POSITION']] for p in gltf['meshes'][nodes[index]['mesh']]['primitives']]
        return np.min([a['min'] for a in access],axis=0),np.max([a['max'] for a in access],axis=0)

    def opening(key,label,m,lo,hi,horizontal,vertical,depth,source,level,group,only_side=None):
        for i,j,k in product((0,1),repeat=3):
            if only_side is not None and k!=only_side:
                continue
            end = (lo,hi)
            p = np.zeros(3)
            p[horizontal],p[vertical],p[depth] = end[i][horizontal],end[j][vertical],end[k][depth]
            # Facing the opening, the ordering reverses on its other face.
            left = i == (k if vertical == 2 else 1-k)
            corner = ('upper' if j else 'lower')+' '+('left' if left else 'right')
            side = np.eye(3)[depth]*(1 if k else -1)
            add(f'{key}-{i}{j}{k}',f'{label}, {corner} opening corner (jamb meets head/sill)',m,p,
                (horizontal,vertical),source,level,group,side)

    def visit(i,parent,group='house',level=None):
        node = nodes[i]
        m = parent @ transform(i)
        e = node.get('extras',{})
        name = node.get('name','')
        if name.startswith('floor') and name[5:].isdigit():
            level = int(name[5:])
        elif name in ('Ground floor', 'Upper floor'):
            level = int(name == 'Upper floor')
        level = e.get('designLevel',level)
        room = e.get('roomScope') or name
        if room and any(s in room.lower() for s in ('kitchen','bedroom','hall','bath','living','carport','facade')):
            group = room
        key = e.get('openingId')
        if key:
            frames = [j for j in node.get('children',[]) if nodes[j].get('name') in ('Vertical frame','Horizontal frame') and 'mesh' in nodes[j]]
            pts = [transform(j) @ [*p,1] for j in frames for p in product(*zip(*bounds(j)))]
            if pts:
                lo,hi = np.min(pts,axis=0),np.max(pts,axis=0)
                opening(key,f'{e["openingKind"]} frame {key} on {e["facade"]}',m,lo,hi,0,1,2,
                        e.get('openingSource') or e.get('src'),level,key)
        elif e.get('renderAperture') and e.get('renderWallId') and e.get('src'):
            # The generated wall header stores its cut stations in wall-local x
            # and the exact head and sill in wall-local z. Recover the wall plane
            # from the header's oriented local bounds, not a photo estimate.
            start,end,sill,head,kind = e['renderAperture']
            if kind!='opening' or head>0:
                lo,hi = bounds(i)
                center = (lo+hi)/2
                span = end-start
                lo = [center[0]-span/2,lo[1],lo[2]-(head-sill)]
                hi = [center[0]+span/2,hi[1],lo[2]+head-sill]
                key = f'{e["renderWallId"]}-{i}'
                label = f'{kind} rough opening {key} ({"upper floor" if level else "ground floor"})'
                # In generated Z-up wall coordinates, +x reads right on -y face.
                # A finish-zone split can shorten this header segment. Its
                # midpoint no longer locates both jambs; leave it unmeasured.
                low, high = bounds(i)
                if abs((high[0]-low[0])-span)<.01:
                    opening(key,label,m,lo,hi,0,2,1,e['src'],level,key)
        if e.get('cabinet',{}).get('id')=='island' and e['cabinet'].get('role')=='top' and e.get('src'):
            # A sink cut can split the top into multiple meshes under the assembly.
            pieces = ([(i,np.eye(4))] if 'mesh' in node else
                      [(j,transform(j)) for j in node.get('children', []) if 'mesh' in nodes[j]
                       and nodes[j].get('extras',{}).get('src') == e['src']])
            vertices = np.asarray([(t @ [*p,1])[:3] for j,t in pieces for p in product(*zip(*bounds(j)))])
            if len(vertices):
                lo,hi = vertices.min(axis=0),vertices.max(axis=0)
                for x,z in product((0,1),repeat=2):
                    p = [(lo,hi)[x][0],hi[1],(lo,hi)[z][2]]
                    if np.min(np.linalg.norm(vertices-p,axis=1)) > .001:
                        continue  # no actual piece supports this bounding-box corner
                    add(f'island-{x}{z}',f'kitchen island countertop top corner at plan {"+X end" if x else "-X end"}/{"+Z side" if z else "-Z side"}',
                        m,p,(0,2),e['src'],level,'kitchen island')
        for j in node.get('children',[]):
            visit(j,m,group,level)

    for i in gltf['scenes'][gltf.get('scene',0)]['nodes']:
        visit(i,np.eye(4))
    return out


def shortlist(points, photo, size, kind):
    if not points:
        return {}
    ranked = []
    pose = photo.get('pose')
    world = np.asarray([row['world'] for row in points.values()])
    groups = set(photo.get('mapped_features',[]))
    view = photo.get('view','').lower()
    projected = None
    if pose:
        f = size[1]/size[0]/(2*np.tan(np.radians(pose['fov'])/2))
        q = look(np.array(pose['eye'],dtype=float),pose['target'],f)
        projected, depth = pixels(q,size,world)
    for idx,(key,row) in enumerate(points.items()):
        score = 0.
        group = row['group']
        if group in groups:
            score += 8
        if group=='kitchen island':
            if kind=='exterior':
                continue
            score += 8 if any(k in view for k in ('kitchen','dining')) else -3
        angles = [0.,90.]
        if pose:
            w,h = size
            uv = projected[idx]
            offset = np.linalg.norm((uv-[w/2,h/2])/[w,h])
            score += 4 - 6*offset if depth[idx] > .2 else -20
            normal = row['normal']
            if normal is not None:
                towards = np.dot(np.array(pose['eye'])-world[idx],normal)
                if towards<=0:
                    continue
            endpoints,_ = pixels(q,size,world[idx]+np.asarray(row['directions'])*.1)
            diff = endpoints-uv
            angles = np.degrees(np.arctan2(diff[:,1],diff[:,0])).tolist()
        elif row['normal'] is not None and key[-1]=='1':
            # No visual association or pose yet: one provisional face per opening.
            continue
        ranked.append((score,key,{**row,'angles':angles}))
    picks = {}
    for _,key,row in sorted(ranked,key=lambda r:(-r[0],r[1])):
        if any(math.dist(r['world'],row['world'])<.045 for r in picks.values()):
            continue
        # Cap the prompt; preserve pairs of jamb/sill/head corners of the same feature.
        picks[key] = row
        if len(picks)==22:
            break
    return picks


def sketch(points):
    # Orthographic in the same world axes for every property; full IDs in prompt,
    # short numbers on the plan keep coincident sill/head labels legible.
    w,h = 608,330
    im = Image.new('RGB',(w,h),'#fafafa'); d = ImageDraw.Draw(im)
    font = ImageFont.load_default(size=13)
    d.text((12,8),'MODEL LANDMARK PLAN  (+X right, +Z down)',fill='black',font=font)
    if not points:
        return im
    xy = np.asarray([p['world'] for p in points.values()])[:,[0,2]]
    lo,hi = xy.min(0),xy.max(0)
    scale = min((w-130)/max(1,hi[0]-lo[0]),(h-90)/max(1,hi[1]-lo[1]))
    lookup = {}
    for key,p,uv in zip(points,points.values(),(xy-lo)*scale+[52,48]):
        loc = tuple(np.rint(uv).astype(int))
        lookup.setdefault(loc,[]).append((key,p['world'][1],p['group']))
    for group in {p['group'] for p in points.values()}:
        positions = [p for p,items in lookup.items() if any(row[2]==group for row in items)]
        if len(positions) == 4 and 'island' in group:
            x,y = zip(*positions); d.rectangle((min(x),min(y),max(x),max(y)),outline='#777',width=2)
        elif len(positions) == 2:
            d.line(positions,fill='#777',width=2)
    mapid = {k:str(i) for i,k in enumerate(points,1)}
    for (x,y),ids in lookup.items():
        d.ellipse((x-3,y-3,x+3,y+3),fill='#ab281e')
        label = '/'.join(mapid[k] for k,_,_ in sorted(ids,key=lambda item:item[1],reverse=True))
        d.text((x+6,y-8),label,fill='#173b60',font=font,stroke_width=1,stroke_fill='#fafafa')
    d.text((12,h-22),'Numbers identify listed junctions; above/below points share a plan position.',fill='black',font=font)
    return im
