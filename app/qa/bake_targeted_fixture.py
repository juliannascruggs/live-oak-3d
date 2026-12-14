"""Run with Blender: --python-exit-code 1 --python app/qa/bake_targeted_fixture.py -- DESIGN.glb."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'unreal/remote'))
import bake_cycles as baker

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
scene = bpy.context.scene
root = next(o for o in scene.objects if 'exportUnits' in o)
assert hasattr(baker, 'repair_coverage'), 'Bake does not yet repair diagnosed coverage loss'
# Entries are world-space probes from the constant-emission control, in editor feet.
stations = [([13.47554, 6.97511, -.38167], [0, 0, -1]),
            ([39.25, 12.39241, -3.65268], [-1, 0, 0])]
fixed = baker.repair_coverage(scene, stations)
assert {o.name for o in fixed} == {'Vertical frame.003', 'Partition 9E5.001'}, fixed
assert baker.repair_coverage(scene, [([1e3, 1e3, 1e3], [1, 0, 0])]) == [], 'No blind repair on a miss'
assert hasattr(baker, 'pose_interior_doors'), 'Bake leaves interior doors closed'
leaf = next(o for o in scene.objects if o.get('src') == 'fpg:7B6/7B8' and o.get('doorLeaf'))
before = leaf.matrix_world @ Vector((0, 0, 0))
opened = baker.pose_interior_doors(root)
assert leaf.name in opened, opened
assert ((leaf.matrix_world @ Vector((0, 0, 0))) - before).length > .35, 'Leaf did not clear doorway'
assert len(opened) >= 9, opened
print('Targeted coverage and opened interior doors PASS:', opened)
