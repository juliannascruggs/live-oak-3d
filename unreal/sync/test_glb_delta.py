import unittest
from glb_delta import Scene, pack, plan


def scene(x=0, colour=1.0, extra=False, geometry=b'1234'):
    doc = {'asset': {'version': '2.0'}, 'scenes': [{'nodes': [0]}],
           'nodes': [{'name':'root','children':[1]+([2] if extra else [])},
                     {'name':'Wall','mesh':0,'translation':[x,0,0],'extras':{'surfaceId':'wall'}},
                     {'name':'Chair','mesh':0,'extras':{'objectId':'chair'}}][:3 if extra else 2],
           'meshes':[{'primitives':[{'attributes':{'POSITION':0},'material':0}]}],
           'materials':[{'pbrMetallicRoughness':{'baseColorFactor':[colour,1,1,1]}}],
           'accessors':[{'bufferView':0,'count':1,'type':'SCALAR','componentType':5126}],
           'bufferViews':[{'buffer':0,'byteLength':4}]}
    return Scene(pack(doc, geometry))


class DeltaTest(unittest.TestCase):
    def test_transform_finish_add_and_delete(self):
        base = scene()
        moved = plan(base.rows, scene(x=1).rows)
        self.assertEqual(len(moved['move']), 1)
        self.assertFalse(moved['replace'] or moved['full'])
        finish = plan(base.rows, scene(colour=.5).rows)
        self.assertEqual(len(finish['replace']), 1)
        self.assertFalse(finish['full'])
        added = scene(extra=True)
        change = plan(base.rows, added.rows)
        self.assertEqual(len(change['replace']), 1)
        self.assertEqual(len(plan(added.rows, base.rows)['remove']), 1)
        raw, mapping = added.subset(change['replace'])
        self.assertEqual(set(mapping.values()), change['replace'])
        self.assertEqual(Scene(raw).rows, {k:added.rows[k] for k in change['replace']})

    def test_shell_edit_patches_only_changed_wall(self):
        before = scene(extra=True)
        after = scene(extra=True, geometry=b'5678')
        # Keep the chair's resource unchanged, even though its GLB index changes.
        after.doc['meshes'].append(before.doc['meshes'][0])
        after.doc['accessors'].append(dict(before.doc['accessors'][0], bufferView=1))
        after.doc['bufferViews'].append({'buffer':0, 'byteOffset':4, 'byteLength':4})
        after.doc['meshes'][1] = {'primitives':[{'attributes':{'POSITION':1},'material':0}]}
        after.doc['nodes'][2]['mesh'] = 1
        after = Scene(pack(after.doc, b'56781234'))
        diff = plan(before.rows, after.rows)
        wall = after.keys[1]
        self.assertFalse(diff['full'])
        self.assertEqual(diff['replace'], {wall})
        self.assertFalse(diff['remove'] or diff['move'])
        subset, mapping = after.subset(diff['replace'])
        self.assertEqual(set(mapping.values()), {wall})
        self.assertEqual(Scene(subset).rows, {wall:after.rows[wall]})

    def test_shell_remove_only_removes_wall(self):
        before = scene(extra=True)
        before.doc['nodes'][0]['children'] = [2]
        after = Scene(pack(before.doc, b'1234'))
        diff = plan(before.rows, after.rows)
        self.assertFalse(diff['full'])
        self.assertEqual(diff['remove'], {before.keys[1]})
        self.assertFalse(diff['replace'])
