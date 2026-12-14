"""Convert Poly Haven island_tree_02 1K into reusable foliage and bare preview GLBs.

Blender --background --python prepare_tree.py -- source.gltf output-directory
Use the published leaves_alpha_1k.png beside the source's textures.
"""
import sys
from pathlib import Path
import bpy

src, dst = map(Path, sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
obj = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
alpha = bpy.data.images.load(str(src.parent/'textures/island_tree_02_leaves_alpha_1k.png'))
alpha.colorspace_settings.name = 'Non-Color'
mat = next(m for m in obj.data.materials if 'leaves' in m.name)
tree = mat.node_tree
bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
tex = tree.nodes.new('ShaderNodeTexImage'); tex.image = alpha
# glTF exporter encodes a Math GREATER_THAN alpha graph as MASK.
cut = tree.nodes.new('ShaderNodeMath'); cut.operation = 'GREATER_THAN'; cut.inputs[1].default_value = .5
tree.links.new(tex.outputs['Color'], cut.inputs[0]); tree.links.new(cut.outputs[0], bsdf.inputs['Alpha'])
# Limit preview geometry before instancing it at surveyed site anchors.
mod = obj.modifiers.new('Walkable tree LOD', 'DECIMATE'); mod.ratio = .065
bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
dst.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(dst/'tree-leafy.glb'), export_image_format='AUTO', export_tangents=True)
bpy.ops.object.mode_set(mode='EDIT')
import bmesh
bm = bmesh.from_edit_mesh(obj.data)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if obj.data.materials[f.material_index] == mat], context='FACES')
bmesh.update_edit_mesh(obj.data)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.export_scene.gltf(filepath=str(dst/'tree-bare.glb'), export_image_format='AUTO', export_tangents=True)
