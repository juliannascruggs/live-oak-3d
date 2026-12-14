"""Sample the same world-space points on Live Oak baked GLBs, independent of UV layout.

blender -b --python-exit-code 1 --python app/qa/bake_thin_probes.py -- before.glb after.glb
Use with a separate constant-emission bake to distinguish missing texels from dark shading.
"""
import sys
from array import array
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import barycentric_transform


# Ray-picked on round 10. Coordinates in editor feet, Y up.
STATIONS = (
    ('ground', 'window stile 3', (13.47554, 6.97511, -.38167), (0, 0, -1)),
    ('ground', 'window stile 21', (.18, 2.34121, -13.14698), (1, 0, 0)),
    ('upper', 'window stile 45', (5.44501, 18.77852, -15.035), (0, 0, 1)),
    ('upper', 'bath partition return', (39.25, 12.39241, -3.65268), (-1, 0, 0)),
    ('upper', 'door leaf middle', (12.82104, 16.03032, -3.35417), (0, 0, -1)),
    ('upper', 'door leaf high', (12.82623, 17.42037, -3.35417), (0, 0, -1)),
)


def basis(xyz):
    x, y, z = xyz
    return Vector((x, -z, y))


def measure(path, stations=STATIONS):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path.resolve()))
    atlases = {}
    for layer in {s[0] for s in STATIONS}:
        obj = bpy.data.objects[layer]
        img, = {n.image for m in obj.data.materials for n in m.node_tree.nodes
                if n.type == 'TEX_IMAGE' and n.image}
        img.colorspace_settings.name = 'Non-Color'  # sample stored display values
        samples = array('f', [0]) * len(img.pixels)
        img.pixels.foreach_get(samples)
        atlases[layer] = (obj, *img.size, samples)
    for layer, name, feet, normal in stations:
        obj, width, height, samples = atlases[layer]
        world = basis(feet) * .3048
        normal = basis(normal)
        inv = obj.matrix_world.inverted()
        ray = inv.to_3x3() @ normal
        hit, point, face_normal, index = obj.ray_cast(inv @ (world + normal * .001), -ray, distance=.002)
        if not hit or face_normal.dot(ray.normalized()) < .99:
            raise ValueError(f'{name}: expected face missing or shifted in {path}')
        face = obj.data.polygons[index]
        vertices = [obj.data.vertices[i].co for i in face.vertices]
        uv = obj.data.uv_layers.active.uv
        coords = [uv[i].vector.to_3d() for i in face.loop_indices]
        u, v, _ = barycentric_transform(point, *vertices, *coords)
        x, y = int(u * width), int(v * height)
        i = 4 * (width * y + x)
        r, g, b = samples[i:i+3]
        yield name, round(255 * (.2126 * r + .7152 * g + .0722 * b))


if __name__ == '__main__':
    for name in sys.argv[sys.argv.index('--') + 1:]:
        print(f'{name}: {dict(measure(Path(name)))}', flush=True)
