import cv2
import numpy as np
import pytest

from marked_listing_cameras import corner_marks, mark_consensus, view_consensus, decode_reply


def test_native_corner_has_two_measured_arms():
    img = np.zeros((280, 520), np.uint8)
    cv2.rectangle(img, (92, 80), (415, 208), 255, -1)
    marks = corner_marks(img)
    for p in [(92, 80), (415, 80), (92, 208), (415, 208)]:
        assert any(np.linalg.norm(np.asarray(m['pixel']) - p) < 3 for m in marks.values())
    assert all(len(m['segments']) == 2 for m in marks.values())
    assert corner_marks(np.zeros_like(img)) == {}


def test_only_same_unique_number_supplies_native_pixels():
    marks = {'17': {'pixel': [42.125, 51.875]}, '18': {'pixel': [98., 80.]}}
    points = {k: {} for k in ('yes', 'no', 'guess', 'reused', 'other', 'unknown')}
    a = dict(yes=17, no=18, guess=[42, 52], reused=18, other=None, unknown=99)
    b = dict(yes=17, no=None, guess=[42, 52], reused=18, other=17, unknown=99)
    rows = mark_consensus(points, marks, a, b)
    assert not any('pixel' in row for row in rows.values())
    b['other'] = 18
    assert mark_consensus(points, marks, a, b)['yes']['pixel'] == [42.125, 51.875]
    assert 'pixel' not in mark_consensus(points, marks, a, b)['guess']


def test_each_used_wall_and_room_need_two_different_families():
    view = dict(room='R1', walls=['W2', 'W1'], station='center')
    rooms = {'R1': {'walls': ['W1', 'W2']}}
    assert view_consensus(rooms, view, {**view, 'walls': ['W1', 'W2']}, ['qwen','claude']) == ('R1', ('W1', 'W2'))
    assert not view_consensus(rooms, view, view, ['qwen','qwen'])
    assert view_consensus(rooms, view, {**view, 'walls': ['W2']}, ['qwen','claude']) == ('R1', ('W2',))
    assert not view_consensus(rooms, {**view,'walls':['W1']}, {**view,'walls':['W2']}, ['qwen','claude'])
    assert not view_consensus(rooms, view, {**view, 'walls': ['W1','W1']}, ['qwen','claude'])


def test_split_worktop_extracts_outer_corners_without_task_lights(tmp_path):
    import json
    import struct
    from named_landmark_catalog import catalog
    src = 'measured worktop'
    gltf = dict(scenes=[{'nodes':[0]}], nodes=[
        dict(name='Ground floor', children=[1]),
        dict(extras={'src':src, 'cabinet':{'id':'island','role':'top'}}, children=[2,3,4]),
        dict(mesh=0, extras={'src':src}, translation=[1,0,0]),
        dict(mesh=0, extras={'src':src}, translation=[-1,0,0]),
        dict(mesh=0, extras={'src':'unrelated light'}, translation=[0,9,0]),
    ], meshes=[{'primitives':[{'attributes':{'POSITION':0}}]}],
        accessors=[{'min':[-1,0,-1], 'max':[1,.1,1]}])
    blob = json.dumps(gltf).encode()
    path = tmp_path/'split.glb'
    path.write_bytes(struct.pack('<4sIII4s', b'glTF', 2, 20+len(blob), len(blob), b'JSON')+blob)
    pts = catalog(path)
    assert len(pts) == 4
    np.testing.assert_allclose(sorted(r['world'] for r in pts.values()),
                               sorted([[round(x/.3048,5),round(.1/.3048,5),round(z/.3048,5)]
                                       for x in (-2,2) for z in (-1,1)]))


def test_duplicate_json_keys_are_invalid_not_last_write_wins():
    assert decode_reply('```json\n{"a": 17}\n```') == {'a': 17}
    with pytest.raises(ValueError):
        decode_reply('{"a": 18, "a": 17}')
