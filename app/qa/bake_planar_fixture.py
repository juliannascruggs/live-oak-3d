"""Run in Blender; two coplanar triangles with disconnected vertices must unwrap together."""
import sys
import bpy
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[-1]).resolve().parent))
module = __import__(Path(sys.argv[-1]).stem)

for split_uv in (False, True):
    mesh = bpy.data.meshes.new('Imported wall with split vertices')
    mesh.from_pydata([(0,0,0),(4,0,0),(4,0,3),(0,0,0),(4,0,3),(0,0,3)], [], [(0,1,2),(3,4,5)])
    uv = mesh.uv_layers.new(name='UVMap')
    for loop in mesh.loops:
        x, _, z = mesh.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (x + (2 if split_uv and loop.index >= 3 else 0), z)
    obj = bpy.data.objects.new('Partition', mesh)
    bpy.context.scene.collection.objects.link(obj)
    getattr(module, 'prepare_planar_faces', lambda o: None)(obj)
    assert sum(p.area for p in mesh.polygons) == 12, 'Changed wall area'
    counts = [len(p.vertices) for p in mesh.polygons]
    assert counts == ([3,3] if split_uv else [4]), f'Planar wall UV seam={split_uv}, faces={counts}'
print('PASS unsplit wall quad, preserved intentional material UV seam')
