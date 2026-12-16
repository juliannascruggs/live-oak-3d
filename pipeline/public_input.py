"""Constrained static GLB profile for stills. Rebuild a fresh GLB; never forward uploads verbatim."""
import json
import math
import re
import struct
from io import BytesIO
from PIL import Image

LIMIT = 16_000_000
EXT = {'KHR_materials_unlit', 'KHR_materials_emissive_strength'}


def require(ok, reason='Unsupported still snapshot'):
    if not ok:
        raise ValueError(reason)


def fields(value, allowed, required=''):
    require(type(value) is dict and set(required.split()) <= value.keys() <= set(allowed.split()))
    return value


def unique(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result)
        result[k] = v
    return result


def read_json(raw):
    def reject(_):
        raise ValueError('Non-finite JSON')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_constant=reject)


def integer(x, low, high):
    require(type(x) is int and low <= x <= high)
    return x


def number(x, low, high):
    require(type(x) in (int,float) and low <= x <= high)
    return x


def array(x, low, high):
    require(type(x) is list and low <= len(x) <= high)
    return x


def vector(x, size, low, high):
    return [number(t, low, high) for t in array(x, size, size)]


def label(x):
    # The exporter labels doors with paired drawing IDs (ABC/DEF).
    require(type(x) is str and re.fullmatch(r'[\w .·+()#,&:–—°\-]{1,120}(?:/[0-9A-F]{1,8})?', x) and '..' not in x)


def metadata(x):
    # Compatibility fields only. Never used or forwarded. Bound depth and size.
    todo = [(x, 0)]
    count = 0
    while todo:
        value, depth = todo.pop()
        count += 1
        require(depth <= 12 and count <= 16000)
        if type(value) is dict:
            require(len(value) <= 2048 and all(len(key) <= 160 for key in value))
            todo.extend((v, depth+1) for v in value.values())
        elif type(value) is list:
            require(len(value) <= 4096)
            todo.extend((v, depth+1) for v in value)
        elif type(value) is str:
            require(len(value) <= 4096)
        elif value is not None and type(value) is not bool:
            number(value, -1e12, 1e12)


def parse_public(raw, media):
    boundary = re.fullmatch(r'multipart/form-data; *boundary=([A-Za-z0-9_-]{1,70})', media)
    require(boundary and 0 < len(raw) <= LIMIT)
    mark = b'--' + boundary[1].encode()
    parts = raw.split(b'\r\n'+mark, 3)
    require(len(parts) == 3 and parts[0].startswith(mark+b'\r\n') and parts[-1] == b'--\r\n')
    payloads = {}
    for part in (parts[0][len(mark):],parts[1]):
        head, sep, data = part[2:].partition(b'\r\n\r\n')
        match = re.fullmatch(rb'Content-Disposition: form-data; name="(snapshot|model)"; filename="(snapshot\.json|design\.glb)"\r\nContent-Type: application/octet-stream', head)
        require(part.startswith(b'\r\n') and sep and match and match[1] not in payloads)
        require((match[1],match[2]) in ((b'snapshot',b'snapshot.json'),(b'model',b'design.glb')))
        payloads[match[1]] = data
    snapshot = payloads[b'snapshot']
    require(len(snapshot) <= 256_000)
    request = fields(read_json(snapshot),'design camera quality','design camera quality')
    require(request['quality'] == 'high')
    design = fields(request['design'], 'version house finishes objects scoped cabinets removed requests productDetails estimate estimateLines surfaceOps directEdits', 'version house')
    require(type(design['version']) is int and design['version'] == 1 and design['house'] == '129371020')
    metadata(design)  # Discard even recognized app bookkeeping. Never honor its URLs or paths.
    if 'objects' in design:
        array(design['objects'], 0, 999)
    c = fields(request['camera'],'eye target fov aspect','eye target fov aspect')
    camera = {k: vector(c[k],3,-1000,1000) for k in ('eye','target')}
    require(math.dist(camera['eye'], camera['target']) >= .001)
    camera.update(fov=number(c['fov'],10,100), aspect=number(c['aspect'],.25,5))
    return normalize_glb(payloads[b'model']), camera


def normalize_glb(raw):
    require(28 < len(raw) <= LIMIT)
    require(struct.unpack_from('<4sII',raw) == (b'glTF',2,len(raw)))
    jlen, kind = struct.unpack_from('<I4s',raw,12)
    require(kind == b'JSON' and 0 < jlen <= 4_000_000 and not jlen % 4 and 28+jlen <= len(raw))
    blen, kind = struct.unpack_from('<I4s',raw,20+jlen)
    require(kind == b'BIN\0' and not blen % 4 and 28+jlen+blen == len(raw))
    source = memoryview(raw)[28+jlen:]
    d = fields(read_json(raw[20:20+jlen]),'asset scene scenes nodes buffers bufferViews accessors meshes materials images textures samplers extensionsUsed', 'asset scene scenes nodes buffers bufferViews accessors meshes materials')
    asset = fields(d['asset'],'version generator','version')
    require(asset['version'] == '2.0' and ('generator' not in asset or re.fullmatch(r'THREE\.GLTFExporter r\d{1,4}',asset['generator'])))
    integer(d['scene'],0,0)
    scene = fields(array(d['scenes'],1,1)[0],'name nodes','nodes')
    if 'name' in scene:
        label(scene['name'])
    b = fields(array(d['buffers'],1,1)[0],'byteLength','byteLength')
    size = integer(b['byteLength'],blen-3,blen)
    require(not any(source[size:]))
    exts = array(d.get('extensionsUsed',[]),0,len(EXT))
    require(set(exts) <= EXT and len(set(exts)) == len(exts))
    views = []
    intervals = []
    for v in array(d['bufferViews'],1,14500):
        fields(v,'buffer byteOffset byteLength byteStride target','buffer byteLength')
        integer(v['buffer'],0,0)
        offset = integer(v.get('byteOffset',0),0,size-1)
        length = integer(v['byteLength'],1,size-offset)
        require(offset % 4 == 0)
        intervals.append((offset,offset+length))
        views.append((source[offset:offset+length], v.get('target'),v.get('byteStride')))
    intervals.sort()
    require(all(a[1] <= b[0] for a,b in zip(intervals,intervals[1:])))
    used_views = set()
    output = bytearray()
    outviews = []

    def view(ix, target, stride):
        ix = integer(ix,0,len(views)-1)
        data, t, s = views[ix]
        require((type(t) is int and t == target or t is None and target is None) and
                (s is None or type(s) is int and s == stride and target == 34962) and ix not in used_views)
        used_views.add(ix)
        return data

    def emit(data, target=None):
        offset = len(output)
        output.extend(data)
        output.extend(b'\0' * (-len(output)%4))
        require(len(output) <= LIMIT)
        v = dict(buffer=0, byteOffset=offset, byteLength=len(data))
        if target is not None:
            v['target'] = target
        outviews.append(v)
        return len(outviews)-1

    accessors, index_max = [], {}
    for a in array(d['accessors'],1,14400):
        fields(a,'bufferView componentType count type min max byteOffset','bufferView componentType count type')
        ct = integer(a['componentType'],5121,5126)
        at = a['type']
        formats = {(5121,'SCALAR'):'B',(5123,'SCALAR'):'H',(5125,'SCALAR'):'I',(5126,'VEC2'):'2f',(5126,'VEC3'):'3f',(5126,'VEC4'):'4f'}
        require((ct,at) in formats)
        fmt = '<'+formats[(ct,at)]
        stride = struct.calcsize(fmt)
        target = 34962 if ct == 5126 else 34963
        count = integer(a['count'],1,400_000)
        integer(a.get('byteOffset',0),0,0)
        data = view(a['bufferView'],target,stride)
        length = stride * count
        require(len(data) in (length, length + (-length % 4)) and not any(data[length:]))
        data = data[:length]
        dims = int(at[-1]) if at != 'SCALAR' else 1
        low, high = ([float('inf')]*dims, [-float('inf')]*dims)
        for row in struct.iter_unpack(fmt,data):
            for i,x in enumerate(row):
                require(0 <= x <= 400_000 if at == 'SCALAR' else -2000 <= x <= 2000)
                low[i] = min(low[i],x)
                high[i] = max(high[i],x)
        for k in ('min','max'):
            if k in a:
                vector(a[k],dims,-400000,400000)
        if at == 'SCALAR':
            index_max[len(accessors)] = high[0]
        accessors.append(dict(bufferView=emit(data,target), componentType=ct, count=count, type=at, min=low, max=high))

    images = []
    pixels = 0
    for i in array(d.get('images',[]),0,16):
        fields(i,'bufferView mimeType','bufferView mimeType')
        fmt = {'image/png':'PNG','image/jpeg':'JPEG'}.get(i['mimeType'])
        data = view(i['bufferView'],None,None)
        require(fmt and len(data) <= 4_000_000)
        with Image.open(BytesIO(data),formats=[fmt]) as im:
            require(im.format == fmt and 1 <= im.width <= 2048 and 1 <= im.height <= 2048 and not getattr(im,'is_animated',False))
            pixels += im.width*im.height
            require(pixels <= 8_000_000)
            # Copy only pixels, not original bytes, metadata, or trailing data.
            fresh = Image.frombytes('RGBA',im.size,im.convert('RGBA').tobytes())
            encoded = BytesIO()
            fresh.save(encoded,'PNG',compress_level=3)
        images.append(dict(bufferView=emit(encoded.getbuffer()),mimeType='image/png'))
    require(len(used_views) == len(views))

    samplers = []
    for s in array(d.get('samplers',[]),0,24):
        fields(s,'magFilter minFilter wrapS wrapT')
        for k, x in s.items():
            opts = {'magFilter':(9728,9729), 'minFilter':(9728,9729,9984,9985,9986,9987)}.get(k,(33071,33648,10497))
            require(type(x) is int and x in opts)
        samplers.append(s)
    textures = []
    for t in array(d.get('textures',[]),0,24):
        fields(t,'sampler source','source')
        integer(t['source'],0,len(images)-1)
        if 'sampler' in t:
            integer(t['sampler'],0,len(samplers)-1)
        textures.append(t)

    def texture(t, extra=None):
        fields(t,'index texCoord'+(' '+extra if extra else ''),'index')
        integer(t['index'],0,len(textures)-1)
        integer(t.get('texCoord',0),0,0)
        if extra in t:
            number(t[extra],0,2)
        return t

    materials = []
    for m in array(d['materials'],1,512):
        fields(m,'name extras pbrMetallicRoughness emissiveFactor alphaMode alphaCutoff doubleSided normalTexture occlusionTexture emissiveTexture extensions')
        if 'name' in m:
            label(m.pop('name'))
        if 'extras' in m:
            metadata(m.pop('extras'))
        p = fields(m.get('pbrMetallicRoughness',{}),'baseColorFactor baseColorTexture metallicFactor roughnessFactor metallicRoughnessTexture')
        for k in ('metallicFactor','roughnessFactor'):
            if k in p:
                number(p[k],0,1)
        if 'baseColorFactor' in p:
            vector(p['baseColorFactor'],4,0,1)
        for k in ('baseColorTexture','metallicRoughnessTexture'):
            if k in p:
                texture(p[k])
        if 'emissiveFactor' in m:
            vector(m['emissiveFactor'],3,0,1)
        if 'doubleSided' in m:
            require(type(m['doubleSided']) is bool)
        require(m.get('alphaMode','OPAQUE') in ('OPAQUE','MASK','BLEND'))
        if 'alphaCutoff' in m:
            number(m['alphaCutoff'],0,1)
        for k,e in [('normalTexture','scale'),('occlusionTexture','strength'),('emissiveTexture',None)]:
            if k in m:
                texture(m[k],e)
        if 'extensions' in m:
            ext = fields(m['extensions'],' '.join(EXT))
            require(ext.keys() <= set(exts))
            if 'KHR_materials_unlit' in ext:
                fields(ext['KHR_materials_unlit'],'')
            if 'KHR_materials_emissive_strength' in ext:
                args = fields(ext['KHR_materials_emissive_strength'],'emissiveStrength','emissiveStrength')
                number(args['emissiveStrength'],0,10)
        materials.append(m)

    meshes, mesh_costs = [], []
    used_accessors = set()
    primitives = 0
    for m in array(d['meshes'],1,3600):
        fields(m,'name primitives','primitives')
        if 'name' in m:
            label(m['name'])
        plist = array(m['primitives'],1,64)
        primitives += len(plist)
        require(primitives <= 4400)
        vc = tc = 0
        for p in plist:
            fields(p,'mode attributes indices material','attributes material')
            integer(p.get('mode',4),4,4)
            integer(p['material'],0,len(materials)-1)
            attrs = fields(p['attributes'],'POSITION NORMAL TANGENT TEXCOORD_0 COLOR_0','POSITION')
            counts = set()
            for k,ix in attrs.items():
                a = accessors[integer(ix,0,len(accessors)-1)]
                used_accessors.add(ix)
                profile = {'TEXCOORD_0':('VEC2',),'TANGENT':('VEC4',),'COLOR_0':('VEC3','VEC4')}.get(k,('VEC3',))
                require(a['componentType'] == 5126 and a['type'] in profile)
                if k in ('NORMAL','TANGENT','COLOR_0'):
                    require(min(a['min']) >= (0 if k == 'COLOR_0' else -1.001) and max(a['max']) <= 1.001)
                counts.add(a['count'])
            require(len(counts)==1)
            n = counts.pop()
            elems = n
            if 'indices' in p:
                ix = integer(p['indices'],0,len(accessors)-1)
                require(ix in index_max and index_max[ix] < n)
                used_accessors.add(ix)
                elems = accessors[ix]['count']
            require(elems % 3 == 0)
            vc += n
            tc += elems//3
        mesh_costs.append((vc,tc))
        meshes.append(dict(primitives=plist))
    require(len(used_accessors) == len(accessors))

    nodes = array(d['nodes'],1,4096)
    roots = array(scene['nodes'],1,64)
    seen = set()
    seen_meshes = set()
    vertices = triangles = 0
    stack = [(i,0,1.,0.) for i in roots]
    while stack:
        i, depth, scale, travel = stack.pop()
        integer(i,0,len(nodes)-1)
        require(i not in seen and depth <= 24)
        seen.add(i)
        node = fields(nodes[i],'name extras children mesh translation rotation scale')
        if 'name' in node:
            label(node.pop('name'))
        if 'extras' in node:
            metadata(node.pop('extras'))
        if 'translation' in node:
            travel += scale * math.hypot(*vector(node['translation'],3,-1000,1000))
        if 'scale' in node:
            s = vector(node['scale'],3,-16,16)
            require(min(map(abs,s)) >= .001)
            scale *= max(map(abs,s))
        if 'rotation' in node:
            r = vector(node['rotation'],4,-1,1)
            require(abs(math.hypot(*r)-1) <= .0001)
        require(travel + scale * 3500 < 60_000)
        if 'mesh' in node:
            ix = integer(node['mesh'],0,len(meshes)-1)
            v,t = mesh_costs[ix]
            vertices += v
            triangles += t
            require(vertices <= 400_000 and triangles <= 250_000)
            seen_meshes.add(ix)
        if 'children' in node:
            stack.extend((j,depth+1,scale,travel) for j in array(node['children'],1,4096))
    require(len(seen)==len(nodes) and len(seen_meshes)==len(meshes))
    clean = dict(asset={'version':'2.0'},scene=0,scenes=[{'nodes':roots}],nodes=nodes,
                 buffers=[{'byteLength':len(output)}],bufferViews=outviews,accessors=accessors,meshes=meshes,materials=materials)
    for k,v in [('images',images),('textures',textures),('samplers',samplers),('extensionsUsed',exts)]:
        if v:
            clean[k] = v
    encoded = json.dumps(clean,allow_nan=False,separators=(',',':')).encode('ascii')
    encoded += b' ' * (-len(encoded)%4)
    total = 28+len(encoded)+len(output)
    require(total <= LIMIT)
    return struct.pack('<4sIII4s',b'glTF',2,total,len(encoded),b'JSON') + encoded + struct.pack('<I4s',len(output),b'BIN\0') + output
