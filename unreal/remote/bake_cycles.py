"""Blender 4.5 background: bake editor GLB daylight to portable unlit atlases.

blender -b -t 10 --python-exit-code 1 --python bake_cycles.py -- input.glb design.json output.glb
"""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import struct

import bpy
from mathutils import Vector


def sun_angles(dt, lat, lon):
    """NOAA fractional-year position, with aware local datetime, true north."""
    h = dt.hour + dt.minute / 60
    g = 2 * math.pi / 365 * (dt.timetuple().tm_yday - 1 + (h - 12) / 24)
    eq = 229.18 * (.000075 + .001868*math.cos(g) - .032077*math.sin(g)
                   - .014615*math.cos(2*g) - .040849*math.sin(2*g))
    dec = .006918 - .399912*math.cos(g) + .070257*math.sin(g) - .006758*math.cos(2*g) + .000907*math.sin(2*g) - .002697*math.cos(3*g) + .00148*math.sin(3*g)
    hour = math.radians((h * 60 + eq + 4 * lon - dt.utcoffset().total_seconds()/60) / 4 - 180)
    lat = math.radians(lat)
    east = -math.cos(dec)*math.sin(hour)
    north = math.cos(lat)*math.sin(dec)-math.sin(lat)*math.cos(dec)*math.cos(hour)
    up = math.sin(lat)*math.sin(dec)+math.cos(lat)*math.cos(dec)*math.cos(hour)
    return math.degrees(math.atan2(east,north))%360, math.degrees(math.asin(up))


def select(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def merged(objects, name):
    for obj in objects:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        if 'UVMap' not in obj.data.uv_layers:
            if obj.data.uv_layers:
                obj.data.uv_layers[0].name = 'UVMap'
            else:
                obj.data.uv_layers.new(name='UVMap')
    select(objects)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(objects) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    return obj


def bake(obj, resolution, folder):
    select([obj])
    uv = obj.data.uv_layers.new(name='DaylightAtlas')
    obj.data.uv_layers.active = uv
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=.003,
                             margin_method='FRACTION', area_weight=.15, correct_aspect=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    # Edit mode and bake can invalidate RNA UV-layer pointers.
    uv_name = 'DaylightAtlas'
    image = bpy.data.images.new(obj.name, resolution, resolution, alpha=False, float_buffer=True)
    made = []
    for mat in set(obj.data.materials):
        if not mat or not mat.use_nodes:
            raise ValueError(f'Missing node material: {obj.name}')
        node = mat.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = image
        mat.node_tree.nodes.active = node
        made.append((mat,node))
    # Preserve existing albedo UVs while writing to the separate atlas.
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR','DIRECT','INDIRECT'},
                        uv_layer=uv_name, margin=4, margin_type='EXTEND')
    for mat,node in made:
        mat.node_tree.nodes.remove(node)
    path = folder/f'{obj.name}.jpg'
    image.file_format = 'JPEG'
    # Tone-map once, in the engine. Viewer must not re-expose these textures.
    image.save_render(str(path), scene=bpy.context.scene)
    bpy.data.images.remove(image)
    img = bpy.data.images.load(str(path), check_existing=False)
    img.pack()
    atlas = [(v.uv.x,v.uv.y) for v in obj.data.uv_layers[uv_name].data]
    while obj.data.uv_layers:
        obj.data.uv_layers.remove(obj.data.uv_layers[0])
    u = obj.data.uv_layers.new(name='UVMap')
    u.data.foreach_set('uv', [c for pair in atlas for c in pair])
    mat = bpy.data.materials.new(obj.name+' · baked daylight')
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    tex = nodes.new('ShaderNodeTexImage'); tex.image = img
    # glTF exporter recognizes this graph as KHR_materials_unlit.
    energy = nodes.new('ShaderNodeEmission')
    out = nodes.new('ShaderNodeOutputMaterial')
    link = mat.node_tree.links.new
    link(tex.outputs['Color'],energy.inputs['Color']); link(energy.outputs[0],out.inputs['Surface'])
    for slot in obj.material_slots:
        slot.material = mat
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    print(f'BAKED {obj.name} {resolution}x{resolution}, {path.stat().st_size} bytes', flush=True)


def mark_unlit(path):
    raw = path.read_bytes()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+size])
    count = 0
    for mat in doc['materials']:
        if not mat.get('name','').endswith(' · baked daylight'):
            continue
        tex = mat.pop('emissiveTexture')
        mat.pop('emissiveFactor',None)
        mat['pbrMetallicRoughness'] = {'baseColorTexture':tex}
        mat.setdefault('extensions',{})['KHR_materials_unlit'] = {}
        count += 1
    if not count:
        raise RuntimeError('No baked atlas textures survived GLB export')
    if 'KHR_materials_unlit' not in doc.setdefault('extensionsUsed',[]):
        doc['extensionsUsed'].append('KHR_materials_unlit')
    text = json.dumps(doc,separators=(',',':')).encode()
    text += b' ' * (-len(text)%4)
    rest = raw[20+size:]
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(text)+len(rest),len(text),b'JSON') + text + rest)


def run(source, design_path, output):
    from datetime import datetime
    t = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    design = json.loads(design_path.read_bytes())
    extras = next((o for o in bpy.context.scene.objects if 'house' in o and 'exportUnits' in o), None)
    if extras is None or extras['house'] != design['house']:
        raise ValueError('Design and GLB refer to different houses')
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = int(os.environ.get('BAKE_SAMPLES','10'))
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 4
    scene.cycles.use_denoising = False
    if os.environ.get('BAKE_METAL') == '1':
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'; prefs.refresh_devices()
        for dev in prefs.devices: dev.use = dev.type == 'METAL'
        if not any(d.use for d in prefs.devices): raise RuntimeError('No Metal Cycles device')
        scene.cycles.device = 'GPU'
    site = design.get('bakeSite') or {'lat':30.246122,'lon':-97.761952,'bearing':30,
                                  'datetime':'2026-04-16T10:30:00-05:00'}
    az, el = sun_angles(datetime.fromisoformat(site['datetime']),site['lat'],site['lon'])
    a,e = (math.radians(x) for x in (az-site['bearing'],el))
    # Blender glTF import maps editor (x,y,z) -> (x,-z,y).
    direction = Vector((math.cos(a)*math.cos(e),-math.sin(a)*math.cos(e),math.sin(e)))
    light = bpy.data.lights.new('Site sun','SUN'); light.energy=2.3;light.angle=math.radians(.75)
    lamp = bpy.data.objects.new('Site sun',light); scene.collection.objects.link(lamp)
    lamp.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
    world = bpy.data.worlds.new('Daylight'); scene.world = world;world.use_nodes=True
    bg = world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.56,.69,1,1);bg.inputs[1].default_value=.58
    scene.view_settings.view_transform = 'AgX'; scene.view_settings.exposure = .6
    scene.render.image_settings.file_format='JPEG';scene.render.image_settings.quality=90
    bins = {}
    for obj in list(scene.objects):
        if obj.type != 'MESH': continue
        chain=[]; p=obj
        while p and p != extras:
            chain.append(p.name);p=p.parent
        layer = 'roof' if any('Sloped roof and parapet' in n or n=='roof' for n in chain) else (
            'upper' if any(n=='Upper floor' or n=='floor2' for n in chain) else (
            'ground' if any(n=='Ground floor' or n=='floor1' for n in chain) else 'site'))
        glass = all((m and ('glaz' in m.name.lower() or 'glass' in m.name.lower() or 'clear entry leaf' in m.name.lower())) for m in obj.data.materials)
        layer += '-glass' if glass else ''
        bins.setdefault(layer,[]).append(obj)
        if glass: obj.hide_render = True
    models={layer:merged(objects,layer) for layer,objects in bins.items()}
    divisor = max(1,int(os.environ.get('BAKE_DIVISOR','1')))
    sizes = {'ground':2048,'upper':2048,'roof':1024,'site':2048}
    for layer,obj in models.items():
        obj['bakedLayer'] = layer.split('-')[0]
        # Keep the context PBR for now: a single UV atlas for roads, terrain,
        # and dense vegetation came back entirely black in the pilot.
        if layer in ('ground','upper','roof'):
            bake(obj,sizes[layer]//divisor,output.parent)
    for layer,obj in models.items():
        if layer.endswith('-glass'): obj.hide_render=False
    root = bpy.data.objects.new('Baked daylight',None);scene.collection.objects.link(root)
    snapshot = {k:v for k,v in design.items() if k not in ('requests','productDetails','bakeSite')}
    root['bakedSnapshot'] = json.dumps(snapshot,separators=(',',':'),ensure_ascii=False)
    root['bakeEngine'] = 'Cycles '+bpy.app.version_string
    root['daylight'] = json.dumps({'azimuth':round(az,2),'elevation':round(el,2),**site})
    for obj in models.values(): obj.parent=root
    select([root,*models.values()])
    bpy.ops.export_scene.gltf(filepath=str(output),use_selection=True,export_extras=True,
                             export_image_format='JPEG',export_jpeg_quality=90)
    mark_unlit(output)
    print(json.dumps({'glb_bytes':output.stat().st_size,'seconds':round(time.monotonic()-t,1),
                      'azimuth':round(az,2),'elevation':round(el,2),'atlases':len(sizes),
                      'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}),flush=True)


if __name__ == '__main__':
    run(*(Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]))
