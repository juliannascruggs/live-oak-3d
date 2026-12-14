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

    def test_base_geometry_change_falls_back(self):
        self.assertTrue(plan(scene().rows, scene(geometry=b'5678').rows)['full'])
