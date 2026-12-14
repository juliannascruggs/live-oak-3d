"""Content-addressed mesh deltas for the Studio's embedded Three.js GLBs."""
import hashlib
import json
import math
import struct
from collections import Counter


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def pack(doc, binary):
    text = encoded(doc)
    text += b' ' * (-len(text) % 4)
    body = struct.pack('<I4s', len(text), b'JSON') + text
    if binary:
        binary += b'\0' * (-len(binary) % 4)
        body += struct.pack('<I4s', len(binary), b'BIN\0') + binary
    return struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body


def linear(node):
    x, y, z, w = node.get('rotation', (0, 0, 0, 1))
    a, b, c = node.get('scale', (1, 1, 1))
    return ((a*(1-2*(y*y+z*z)), b*2*(x*y-z*w), c*2*(x*z+y*w)),
            (a*2*(x*y+z*w), b*(1-2*(x*x+z*z)), c*2*(y*z-x*w)),
            (a*2*(x*z-y*w), b*2*(y*z+x*w), c*(1-2*(x*x+y*y))))


class Resources:
    """Remap indices and embed only resources actually used by selected meshes."""
    def __init__(self, scene):
        self.scene = scene
        self.tables = {}
        self.ids = {}
        self.binary = bytearray()

    def use(self, table, idx):
        key = table, idx
        if key in self.ids:
            return self.ids[key]
        value = self.scene.item(table, idx, self.use, self.view)
        rows = self.tables.setdefault(table, [])
        self.ids[key] = len(rows)
        rows.append(value)
        return self.ids[key]

    def view(self, value, raw):
        offset = len(self.binary)
        self.binary.extend(raw)
        self.binary.extend(b'\0' * (-len(raw) % 4))
        return dict(value, buffer=0, byteOffset=offset, byteLength=len(raw))


class Scene:
    def __init__(self, raw):
        end = 20 + struct.unpack_from('<I', raw, 12)[0]
        self.doc = json.loads(raw[20:end])
        self.binary = memoryview(raw)[end+8:]
        self.nodes = self.doc['nodes']
        self.roots = self.doc['scenes'][self.doc.get('scene', 0)]['nodes']
        self.rows, self.keys, self.parents, self.cache = {}, {}, {}, {}
        self.walk(self.roots, (), None, (), (0, 0, 0), linear({}), {}, set())
        if not self.rows:
            raise ValueError('Snapshot has no mesh nodes')

    def item(self, table, idx, use, view):
        row = self.doc[table][idx]
        if table == 'bufferViews':
            offset = row.get('byteOffset', 0)
            size = row['byteLength']
            if row['buffer'] != 0 or offset < 0 or size < 0 or offset+size > len(self.binary):
                raise ValueError('Invalid embedded GLB buffer view')
            return view({k:v for k,v in row.items() if k not in ('buffer','byteOffset','byteLength')}, self.binary[offset:offset+size])
        if table in ('accessors', 'images'):
            if 'sparse' in row or 'uri' in row or 'bufferView' not in row:
                raise ValueError('Expected dense, embedded GLB resources')
            return dict(row, bufferView=use('bufferViews', row['bufferView']))
        if table == 'meshes':
            prims = []
            for p in row['primitives']:
                if 'extensions' in p or 'targets' in p:
                    raise ValueError('Unsupported mesh primitive')
                n = dict(p, attributes={k:use('accessors', i) for k,i in p['attributes'].items()})
                if 'indices' in p:
                    n['indices'] = use('accessors', p['indices'])
                if 'material' in p:
                    n['material'] = use('materials', p['material'])
                prims.append(n)
            return dict(row, primitives=prims)
        if table == 'textures':
            if 'extensions' in row:
                raise ValueError('Unsupported texture source')
            return {k:use({'source':'images','sampler':'samplers'}[k], v) if k in ('source','sampler') else v for k,v in row.items()}
        if table == 'materials':
            def material(value):
                if not isinstance(value, dict):
                    return value
                return {k: (dict(v, index=use('textures', v['index'])) if k.lower().endswith('texture') and isinstance(v, dict) and 'index' in v else material(v)) for k,v in value.items()}
            return material(row)
        return row

    def hash_item(self, table, idx):
        k = table, idx
        if k not in self.cache:
            value = self.item(table, idx, self.hash_item, lambda row, raw: [row, hashlib.sha256(raw).hexdigest()])
            # Exporter-generated resource names can be renumbered by unrelated edits.
            value.pop('name', None) if isinstance(value, dict) else None
            self.cache[k] = digest(value)
        return self.cache[k]

    def walk(self, indices, path, parent, orientation, pos, matrix, inherited, visited):
        counts = Counter()
        for idx in indices:
            if idx in visited:
                raise ValueError('GLB nodes must form a tree')
            visited.add(idx)
            n = self.nodes[idx]
            if 'matrix' in n or 'skin' in n:
                raise ValueError('Expected static Studio TRS nodes')
            self.parents[idx] = parent
            extras = n.get('extras', {})
            explicit = ('object:'+extras['objectId'] if extras.get('objectId') else extras.get('surfaceId'))
            name = ['id', explicit] if explicit else ['name', n.get('name','')]
            name = tuple(name)
            counts[name] += 1
            here = path + ((name, counts[name]),)
            rot_scale = orientation + ((n.get('rotation'), n.get('scale')),)
            point = [n.get('translation', [0,0,0])[j] for j in range(3)]
            world = tuple(pos[i]+sum(matrix[i][j]*point[j] for j in range(3)) for i in range(3))
            local = linear(n)
            combined = tuple(tuple(sum(matrix[i][k]*local[k][j] for k in range(3)) for j in range(3)) for i in range(3))
            meta = {**inherited, **extras}
            if 'mesh' in n:
                key = digest(here)
                self.keys[idx] = key
                mesh = self.doc['meshes'][n['mesh']]
                geometry = [(self.hash_item('accessors', p['attributes']['POSITION']),
                             self.hash_item('accessors', p['indices']) if 'indices' in p else None,
                             p.get('mode', 4)) for p in mesh['primitives']]
                self.rows[key] = {'geometry':digest(geometry), 'mesh':self.hash_item('meshes',n['mesh']),
                                  'basis':digest(rot_scale), 'pos':list(world),
                                  'editable':bool(not meta.get('editableWall') and (meta.get('objectId') or str(meta.get('surfaceId','')).startswith('added:') or meta.get('editObject') or meta.get('cabinet'))),
                                  'stable':meta.get('surfaceId') or ('object:'+meta['objectId'] if meta.get('objectId') else None),
                                  'label':meta.get('semanticLabel')}
            self.walk(n.get('children', ()), here, idx, rot_scale, world, combined, meta, visited)

    def subset(self, keys):
        selected = {i for i,k in self.keys.items() if k in keys}
        keep = set(selected)
        for i in selected:
            while self.parents[i] is not None:
                i = self.parents[i]
                keep.add(i)
        ids = {i:j for j,i in enumerate(sorted(keep))}
        resources = Resources(self)
        nodes = []
        for i in ids:
            node = {k:v for k,v in self.nodes[i].items() if k not in ('children','mesh')}
            if i in selected:
                node['mesh'] = resources.use('meshes', self.nodes[i]['mesh'])
            children = [ids[j] for j in self.nodes[i].get('children', ()) if j in keep]
            if children:
                node['children'] = children
            nodes.append(node)
        doc = {k:self.doc[k] for k in ('asset','extensionsUsed','extensionsRequired') if k in self.doc}
        doc.update(nodes=nodes, scenes=[{'nodes':[ids[i] for i in self.roots if i in keep]}], **resources.tables)
        if resources.binary:
            doc['buffers'] = [{'byteLength':len(resources.binary)}]
        return pack(doc, bytes(resources.binary)), {ids[i]: self.keys[i] for i in selected}


def plan(previous, current):
    old, new = previous.keys(), current.keys()
    replace, move, retag = new - old, set(), set()
    remove = old - new
    full = any(not current[k]['editable'] for k in replace) or any(not previous[k]['editable'] for k in remove)
    for k in old & new:
        a,b = previous[k], current[k]
        geometric = a['geometry'] != b['geometry']
        if geometric and not (a['editable'] and b['editable']):
            full = True
        if a['mesh'] != b['mesh'] or a['basis'] != b['basis']:
            replace.add(k)
        elif math.dist(a['pos'], b['pos']) > 1e-7:
            move.add(k)
        elif a != b:
            retag.add(k)
    return dict(full=full, replace=replace, remove=remove, move=move, retag=retag)
