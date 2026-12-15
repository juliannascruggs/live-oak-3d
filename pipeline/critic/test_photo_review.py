import json

import pytest

from finder import inspect


def test_pair_is_evidence_not_a_geometry_license(tmp_path):
    photo, model = tmp_path/'source.jpg', tmp_path/'render.png'
    photo.write_bytes(b'photo'); model.write_bytes(b'model')
    observations = [dict(kind='finish', zone='upper', view='model', element='window trim',
                         detail='dark trim in photo, white trim in model', location=[30, 40],
                         photo_location=[32, 48], basis='appearance'),
                    dict(kind='opening', zone='upper', view='model', element='window',
                         detail='window sits higher in model', location=[50, 30],
                         photo_location=[55, 35], basis='geometry')]
    def call(role, prompt, images):
        assert images == {'model': model, 'real-photo': photo}
        assert 'approximate' in prompt.lower()
        rows = observations if role == 'proposer' else [dict(id=f'F{i}', verdict='survives',
            reason='visible difference', counter='could be shadow', correspondence='same-feature') for i in (1,2)]
        return dict(text=json.dumps(rows), company_route=role, returned=role)
    r = inspect({'model': model}, 3, tmp_path/'review', call=call, photo=photo)
    assert [p['id'] for p in r['photo_appearance']] == ['F1']
    assert [p['id'] for p in r['photo_needs_geometry']] == ['F2']
    assert set(r['images']) == {'model','real-photo'}


def test_vague_pair_and_misidentified_correspondence_cannot_count(tmp_path):
    path = tmp_path/'image'; path.write_bytes(b'image')
    claim = dict(kind='finish', zone='upper', view='model', detail='lighter finish', location=[20, 30],
                 photo_location=[20, 30], basis='appearance', element='wall')
    def call(role, prompt, images):
        rows = [claim] if role=='proposer' else [dict(id='F1', verdict='survives',
               reason='lighter', counter='different wall', correspondence='uncertain')]
        return dict(text=json.dumps(rows),company_route=role,returned=role)
    r = inspect({'model':path},3,tmp_path/'review',call=call,photo=path)
    assert not r['photo_appearance'] and not r['surviving']
    claim['photo_location'] = [101, 50]
    with pytest.raises(ValueError, match='photo evidence'):
        inspect({'model':path},3,tmp_path/'review2',call=call,photo=path)


@pytest.mark.parametrize('element,detail,expected', [
    ('planter edging','missing edge beside entry path', 'unclassified'),
    ('fence panel','missing plinth beneath fence panels', 'unclassified'),
    ('fence lower rail','rail intersects terrain and is buried', 'front fence'),
    ('entry walkway','approach path disconnected from door', 'entry approach'),
])
def test_replay_requires_the_actual_object_and_symptom(element, detail, expected):
    from rescore import classify
    assert classify(dict(element=element,detail=detail),strict=True)['element'] == expected
