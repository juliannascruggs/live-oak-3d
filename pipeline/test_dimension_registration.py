from dimension_registration import resolve_offsets


def test_two_axes_and_independent_source_agreement_are_required():
    plan = {'source': 'permit', 'offsets': {'x': [-41, -42], 'z': [4, 6]}}
    survey = {'source': 'survey', 'offsets': {'x': [-43], 'z': [5]}}
    assert resolve_offsets([plan, survey])['shiftIn'] == [-42.25, 5]
    for other in [None, {'source': 'permit', 'offsets': survey['offsets']},
                  {'source': 'survey', 'offsets': {'x': [-43]}},
                  {'source': 'survey', 'offsets': {'x': [-43], 'z': [8]}}]:
        assert resolve_offsets([plan] + ([other] if other else []))['shiftIn'] is None
