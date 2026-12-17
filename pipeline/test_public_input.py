import json
import struct
import unittest
from unittest.mock import patch

from test_public_render import PublicPolicy


def mesh(change=lambda doc: None, vertices=None):
    data = struct.pack('<9f', *(vertices or [0,0,0, 1,0,0, 0,1,0]))
    doc = {'asset':{'version':'2.0'}, 'scene':0, 'scenes':[{'nodes':[0]}], 'nodes':[{'mesh':0}],
           'buffers':[{'byteLength':len(data)}], 'bufferViews':[{'buffer':0,'byteLength':len(data),'target':34962,'byteStride':12}],
           'accessors':[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3'}],
           'materials':[{}], 'meshes':[{'primitives':[{'attributes':{'POSITION':0},'material':0,'mode':4}]}]}
    change(doc)
    raw = json.dumps(doc).encode(); raw += b' ' * (-len(raw)%4)
    return struct.pack('<4sII',b'glTF',2,28+len(raw)+len(data))+struct.pack('<I4s',len(raw),b'JSON')+raw+struct.pack('<I4s',len(data),b'BIN\0')+data


def upload(model=None, snapshot=None):
    if snapshot is None:
        snapshot = json.dumps({'design':{'version':1,'house':'129371020'},'quality':'high',
                               'camera':{'eye':[2,2,2],'target':[0,0,0],'fov':45,'aspect':1.6}}).encode()
    return (b'--test\r\nContent-Disposition: form-data; name="snapshot"; filename="snapshot.json"\r\nContent-Type: application/octet-stream\r\n\r\n'+snapshot+
            b'\r\n--test\r\nContent-Disposition: form-data; name="model"; filename="design.glb"\r\nContent-Type: application/octet-stream\r\n\r\n'+(mesh() if model is None else model)+b'\r\n--test--\r\n')


class AdmissionChecks(PublicPolicy):
    def assert_rejected(self, body, expected=422):
        with patch.object(self.server, 'check_worker', return_value='offline') as ready, patch('public_render.still') as still:
            actual = self.req('POST', '/render', 'https://designease.org', body=body,
                              **{'Content-Type':'multipart/form-data; boundary=test'})
            self.assertEqual(actual, expected)
            ready.assert_not_called()
            still.assert_not_called()
            self.assertFalse(self.server.busy)

    def test_malformed_json(self): self.assert_rejected(upload(snapshot=b'{'))
    def test_oversized(self):
        self.assertEqual(self.req('POST','/render','https://designease.org',body=b'', **{
            'Content-Type':'multipart/form-data; boundary=test','Content-Length':'16000001'}),413)
    def test_too_many_design_objects(self):
        self.assert_rejected(upload(snapshot=json.dumps({'design':{'version':1,'house':'129371020','objects':[{}]*1000},
            'quality':'high', 'camera':{'eye':[2,2,2],'target':[0,0,0],'fov':45,'aspect':1.6}}).encode()))
    def test_duplicate_json_keys(self):
        self.assert_rejected(upload(snapshot=b'{"quality":"high","quality":"high"}'))
    def test_unknown_fields(self): self.assert_rejected(upload(mesh(lambda d: d.update(cameras=[]))))
    def test_scriptlike_name(self): self.assert_rejected(upload(mesh(lambda d: d['nodes'][0].update(name='print("test")'))))
    def test_path_name(self): self.assert_rejected(upload(mesh(lambda d: d['nodes'][0].update(name='../example'))))
    def test_nonfinite_vertices(self): self.assert_rejected(upload(mesh(vertices=[float('nan')]+[0]*8)))
    def test_huge_vertices(self): self.assert_rejected(upload(mesh(vertices=[1e20]+[0]*8)))
    def test_object_flood(self): self.assert_rejected(upload(mesh(lambda d: d.update(nodes=[{'mesh':0}]*4100))))
    def test_external_texture(self): self.assert_rejected(upload(mesh(lambda d: d.update(images=[{'uri':'https://example.com/reference.png'}]))))
    def test_bad_index_count(self): self.assert_rejected(upload(mesh(lambda d: d['accessors'][0].update(count=1000))))
    def test_bake_refused(self): self.assert_rejected(upload().replace(b'"high"',b'"baked"'))
    def test_repeated_part(self): self.assert_rejected(upload().replace(b'name="model"',b'name="snapshot"'))

    def test_success_discards_names_and_metadata(self):
        from public_input import parse_public
        model = mesh(lambda d: d['nodes'][0].update(name='Test block', extras={'label':'ignored'}))
        out, camera = parse_public(upload(model), 'multipart/form-data; boundary=test')
        doc = json.loads(out[20:20+struct.unpack_from('<I',out,12)[0]])
        self.assertEqual(doc['nodes'], [{'mesh':0}])
        self.assertNotIn(b'Test block',out)
        self.assertEqual(camera['fov'],45)
