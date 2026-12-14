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
sys.path.insert(0, str(Path(__file__).resolve().parent))
from bake_rules import atlas_layer, missing_triangles, ceiling_fill_power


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


def prepare_planar_faces(obj):
    """Reconnect imported glTF triangles before creating lightmap charts.

    Work on one source wall at a time. Never weld adjacent solids, and never
    dissolve a material edge, a corner, or a discontinuity in the albedo UVs.
    """
    import bmesh
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
        bmesh.ops.join_triangles(bm, faces=list(bm.faces), cmp_uvs=True,
                                 cmp_materials=True, angle_face_threshold=math.radians(.01),
                                 angle_shape_threshold=math.radians(.01))
        bm.normal_update()
        bm.to_mesh(obj.data)
    finally:
        bm.free()
    obj.data.update()


# Constant-emission failures, not a list of all dark-looking materials.
# These observations are for the registered Live Oak model only. Other houses
# can supply their own coverage probes using the same station format.
LIVE_OAK_COVERAGE = [((13.47554, 6.97511, -.38167), (0, 0, -1)),
                     ((39.25, 12.39241, -3.65268), (-1, 0, 0))]


def editor_basis(xyz):
    x, y, z = xyz
    return Vector((x, -z, y))


def repair_coverage(scene, stations):
    """Reconnect only source meshes hit at a proven missing-coverage station."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    picked = []
    for feet, axis in stations:
        point = editor_basis(feet) * .3048
        normal = editor_basis(axis)
        hit, impact, n, _, obj, _ = scene.ray_cast(depsgraph, point + normal * .001, -normal, distance=.002)
        if not hit or n.dot(normal) < .99:
            continue
        if not (obj.name.startswith('Vertical frame') and obj.parent and obj.parent.name.startswith('window')
                or obj.get('wallSolid') and obj.name.startswith('Partition ')):
            continue
        if obj not in picked:
            picked.append(obj)
    for obj in picked:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        prepare_planar_faces(obj)
    print('Coverage repair:', [o.name for o in picked], flush=True)
    return picked


def pose_interior_doors(root):
    """Stage hinged leaves in the bake copy, preserving the source wall cuts."""
    from mathutils import Matrix
    from mathutils.bvhtree import BVHTree

    def bounds(obj):
        verts = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
        return [tuple(f(v[i] for v in verts) for i in range(3)) for f in (min, max)]

    def tree(obj):
        return BVHTree.FromPolygons([obj.matrix_world @ v.co for v in obj.data.vertices],
                                    [p.vertices[:] for p in obj.data.polygons])

    solids = [o for o in root.children_recursive if o.type == 'MESH']
    leaves = [o for o in solids if o.get('doorLeaf') and o.parent
              and o.parent.name.startswith('Door hinge')]
    hinges = {leaf.parent for leaf in leaves}
    cache = {o: bounds(o) for o in solids if o.parent not in hinges}
    opened = []
    for leaf in leaves:
        hinge = leaf.parent
        # Pocket and wide multi-panel placeholders do not have a measured pivot.
        bb = bounds(leaf)
        if 'pocket' in leaf.get('src', '').lower() or max(bb[1][i]-bb[0][i] for i in (0, 1)) > 1.1:
            continue
        others = [o for o in solids if o.parent != hinge]
        xmin, ymin, zmin = bb[0]; xmax, ymax, zmax = bb[1]
        nearby = []
        for o in others:
            lo, hi = cache[o] if o in cache else bounds(o)
            if all(a-.95 < d and b+.95 > c for a, b, c, d in
                   zip((xmin, ymin, zmin+.95), (xmax, ymax, zmax-.95), lo, hi)):
                nearby.append((o, lo, hi))
        world = hinge.matrix_world.copy()
        def clear():
            for part in hinge.children:
                if part.type != 'MESH':
                    continue
                lo, hi = bounds(part)
                near = [o for o, a, b in nearby if all(x < w and y > z for x, y, z, w in zip(lo, hi, a, b))]
                if not near:
                    continue
                v = tree(part)
                if any(v.overlap(tree(o)) for o in near):
                    return False
            return True

        # Prefer the sourced swing if present. The old measured DXF has only
        # jambs; test both sides for the render pose instead of asserting handing.
        source_swing = hinge.get('bakeSwing')
        signs = [1 if source_swing > 0 else -1] if source_swing else [1, -1]
        # The hinge frame still uses the editor's Y-up local axes.
        done = False
        for angle in (88, 80, 70, 60):
            for sign in signs:
                # Seat the pivot on the swing-side face of the jamb. The old
                # leaf sat at the wall centre solely to display a closed door.
                for offset in (.19, .25, .31):
                    hinge.matrix_world = world @ Matrix.Translation((.17, 0, -sign*offset)) @ Matrix.Rotation(math.radians(sign*angle), 4, 'Y')
                    bpy.context.view_layer.update()
                    if clear():
                        done = True
                        break
                if done:
                    break
            if done:
                break
        if done:
            opened.append(leaf.name)
        else:
            hinge.matrix_world = world
            bpy.context.view_layer.update()
    print('Open interior door poses:', opened, flush=True)
    return opened


def merged(objects, name, *, planar=False):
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
        if planar and obj.name.startswith(('Inside finish', 'Partition ', 'Facade ')):
            prepare_planar_faces(obj)
    select(objects)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(objects) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    return obj


def denoise_atlas(image, path, resolution):
    # Cycles render denoising does not run for object.bake. Run OIDN explicitly
    # over the float, scene-linear atlas before AgX or JPEG encoding.
    scene = bpy.data.scenes.new('Atlas denoise')
    try:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
        scene.render.resolution_x = scene.render.resolution_y = resolution
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.quality = 95
        current = bpy.context.scene.view_settings
        scene.view_settings.view_transform = current.view_transform
        scene.view_settings.exposure = current.exposure
        scene.view_settings.look = current.look
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        source = tree.nodes.new('CompositorNodeImage'); source.image = image
        smooth = tree.nodes.new('CompositorNodeDenoise'); smooth.prefilter = 'ACCURATE'
        output = tree.nodes.new('CompositorNodeComposite')
        tree.links.new(source.outputs['Image'], smooth.inputs['Image'])
        tree.links.new(smooth.outputs['Image'], output.inputs['Image'])
        data = bpy.data.cameras.new('Atlas camera')
        cam = bpy.data.objects.new('Atlas camera', data)
        scene.collection.objects.link(cam); scene.camera = cam
        try:
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=scene.name)
        finally:
            bpy.data.objects.remove(cam, do_unlink=True)
            bpy.data.cameras.remove(data)
    finally:
        bpy.data.scenes.remove(scene)


def tessellate_large_surfaces(obj, max_edge=1.5):
    """Subdivide long faces in the bake copy, preserving material UVs."""
    import bmesh
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        for _ in range(4):
            long = [edge for edge in bm.edges if edge.calc_length() > max_edge]
            if not long:
                break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
        bm.normal_update()
        bm.to_mesh(obj.data)
    finally:
        bm.free()
    obj.data.update()


def bake(obj, resolution, folder):
    tessellate_large_surfaces(obj)
    select([obj])
    uv_name = 'DaylightAtlas'
    obj.data.uv_layers.active = obj.data.uv_layers.new(name=uv_name)
    for padding in (12, 8, 4, 2, 1):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=padding/resolution,
                                 margin_method='FRACTION', area_weight=.15, correct_aspect=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        # Count on the exact target atlas; genuinely dark texels are not holes.
        obj.data.calc_loop_triangles()
        uv = obj.data.uv_layers[uv_name].data
        triangles = [(t.polygon_index, tuple(tuple(uv[i].uv) for i in t.loops))
                     for t in obj.data.loop_triangles if t.area > 1e-10]
        missing = missing_triangles(list(enumerate(p for _,p in triangles)), resolution)
        covered = {f for i,(f,_) in enumerate(triangles) if i not in missing}
        holes = {f for f,_ in triangles} - covered
        # An oversized margin can collapse nearly every chart. Retry only that
        # atlas, leaving ordinary small-chart misses visible in the report.
        if len(holes) <= len(covered):
            break
    print(json.dumps({'coverage_layer':obj.name,'faces':len(covered|holes),
                      'zero_coverage_faces':len(holes),'zero_coverage_triangles':len(missing)}),flush=True)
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
                        uv_layer=uv_name, margin=6, margin_type='EXTEND')
    for mat,node in made:
        mat.node_tree.nodes.remove(node)
    path = folder/f'{obj.name}.jpg'
    if os.environ.get('BAKE_DEBUG'):
        image.save_render(str(folder/f'{obj.name}-raw.jpg'), scene=bpy.context.scene)
    denoise_atlas(image, path, resolution)
    bpy.data.images.remove(image)
    print(f'BAKED {obj.name} {resolution}x{resolution}, {path.stat().st_size} bytes', flush=True)
    return path


def install_atlas(obj, path):
    uv_name = 'DaylightAtlas'
    img = bpy.data.images.load(str(path), check_existing=False)
    # Sparse coverage check catches empty/black atlases before returning a GLB.
    width, height = img.size
    from array import array
    pixels = array('f', [0]) * len(img.pixels)
    img.pixels.foreach_get(pixels)
    sample = [pixels[4*(y*width+x)] for y in range(3,height,23) for x in range(3,width,19)]
    if sum(v > .04 for v in sample) < max(1,len(sample)*.01):
        raise RuntimeError(f'{obj.name} atlas has no usable light coverage')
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
    # Trial only: the matched whole-house scan gained unexplained tracks.
    trial = os.environ.get('BAKE_TARGETED_TRIAL')
    if trial in ('1', 'coverage'):
        stations = design.get('bakeCoverageProbes', LIVE_OAK_COVERAGE if design['house'] == '129371020' else [])
        repair_coverage(scene, stations)
    if trial in ('1', 'doors'):
        pose_interior_doors(extras)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = int(os.environ.get('BAKE_SAMPLES','128'))
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 6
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
    light = bpy.data.lights.new('Site sun','SUN'); light.energy=2.0;light.angle=math.radians(2.4);light.color=(1,.947,.867)
    lamp = bpy.data.objects.new('Site sun',light); scene.collection.objects.link(lamp)
    lamp.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
    world = bpy.data.worlds.new('Daylight'); scene.world = world;world.use_nodes=True
    bg = world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.94,.97,1,1);bg.inputs[1].default_value=.78
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = .75
    # Invisible photographic fill, not invented physical fixtures in the model.
    for name, anchor, offset, watts, size in (
        ('Kitchen fill', 'Island counter', (0,0,1.63), 67, 2.2),
        ('Living fill', 'TV above fireplace', (-.55,2.7,.48), 65, 1.8),
        ('Primary fill', 'Desk top', (0,1.05,1.5), 85, 2.0),
        ('Bath bounce', 'Freestanding tub', (.57,-.24,1.42), 52, .85),
    ):
        mesh = scene.objects.get(anchor)
        if not mesh:
            continue
        data = bpy.data.lights.new(name, 'AREA'); data.energy = watts; data.size = size
        data.color = (1,.95,.88)
        fill = bpy.data.objects.new(name,data); scene.collection.objects.link(fill)
        anchor_point = mesh.matrix_world.translation
        fill.location = anchor_point + Vector(offset)
        if name == 'Living fill':
            fill.rotation_euler = (anchor_point - fill.location).to_track_quat('-Z', 'Y').to_euler()
    # Local fill only; locate the ceiling from the actual exported solids.
    depsgraph = bpy.context.evaluated_depsgraph_get()
    up = Vector((0,0,1))
    for obj in list(scene.objects):
        lumens = obj.get('bakeRoomLumens', obj.get('bakeHallLumens', 0))
        if obj.type != 'EMPTY' or not lumens:
            continue
        point = obj.matrix_world.translation
        hit, ceiling, normal, *_ = scene.ray_cast(depsgraph, point, up, distance=3.5)
        watts = ceiling_fill_power(lumens, normal.z, ceiling.z-point.z) if hit else None
        if watts is None:
            continue
        hall = obj.name.startswith('Hall lighting anchor')
        print(f'Placed local fill {obj.name}: {watts:.1f} W', flush=True)
        data = bpy.data.lights.new('Hall ceiling fill' if hall else 'Room ceiling fill','AREA')
        data.energy = watts; data.size = .38 if hall else .8; data.color = (1,.91,.79) if hall else (1,.97,.93)
        fill = bpy.data.objects.new(data.name,data); scene.collection.objects.link(fill)
        fill.location = ceiling - up*.10
    # Warm downward emitters follow the source-mounted diffuser meshes.
    for obj in list(scene.objects):
        lumens = obj.get('renderLamp', 0)
        if not isinstance(lumens, (int, float)) or not 0 < lumens <= 3000:
            continue
        data = bpy.data.lights.new('Fixture downlight', 'SPOT')
        data.energy = lumens / 44
        data.color = (1, .85, .68)
        data.spot_size = math.radians(95)
        data.spot_blend = .68
        data.shadow_soft_size = .04
        lamp = bpy.data.objects.new('Fixture downlight', data)
        scene.collection.objects.link(lamp)
        lamp.location = obj.matrix_world.translation - Vector((0, 0, .009))
    # A diffuse-only atlas misses the subtle daylight reflection on a dark screen.
    # Keep the preview screen off, but retain a dark-gray minimum reflectance.
    screen = scene.objects.get('TV above fireplace')
    if screen is not None and screen.type == 'MESH':
        for mat in screen.data.materials:
            bsdf = next((node for node in mat.node_tree.nodes if node.type == 'BSDF_PRINCIPLED'), None) if mat and mat.use_nodes else None
            if bsdf and not bsdf.inputs['Base Color'].is_linked:
                bsdf.inputs['Base Color'].default_value = (.022, .024, .026, 1)
    scene.render.image_settings.file_format='JPEG';scene.render.image_settings.quality=90
    bins = {}
    for obj in list(scene.objects):
        if obj.type != 'MESH': continue
        chain=[]; p=obj
        while p and p != extras:
            chain.append(p.name);p=p.parent
        layer = atlas_layer(chain)
        glass = all((m and ('glaz' in m.name.lower() or 'glass' in m.name.lower() or 'clear entry leaf' in m.name.lower())) for m in obj.data.materials)
        floor = not glass and layer in ('ground','upper') and (obj.get('surface') == 'floors' or obj.get('kind') == 'floor')
        trim = layer in ('ground','upper') and obj.get('renderTrim') == 'baseboard'
        layer += '-glass' if glass else '-finish' if floor else '-trim' if trim else ''
        bins.setdefault(layer,[]).append(obj)
        if glass: obj.hide_render = True
    models={layer:merged(objects,layer,planar=layer in ('ground','upper','roof')) for layer,objects in bins.items()}
    divisor = max(1,int(os.environ.get('BAKE_DIVISOR','1')))
    # Thin baseboard charts can become sub-pixel or entirely occluded. Keep
    # source paint at playback. In the diffuse bake, omit micro-shadow rays
    # from this sub-inch decorative trim only, not walls or furniture.
    for layer, obj in models.items():
        if layer.endswith('-trim'):
            obj.visible_shadow = False
            obj.visible_diffuse = False
    sizes = {'ground':4096,'upper':4096,'roof':2048,'ground-finish':2048,'upper-finish':2048}
    atlases = {}
    for layer,obj in models.items():
        obj['bakedLayer'] = layer.split('-')[0]
        # Site retains PBR; defer atlas installation so all bounces see the
        # source materials, not previously baked light turned into emitters.
        if layer in sizes:
            if layer.endswith('-finish'):
                obj['bakedFloorFinish'] = True
            atlases[layer] = bake(obj,sizes[layer]//divisor,output.parent)
    for layer,path in atlases.items():
        install_atlas(models[layer],path)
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
                      'azimuth':round(az,2),'elevation':round(el,2),'atlases':len(atlases),
                      'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}),flush=True)


if __name__ == '__main__':
    run(*(Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]))
