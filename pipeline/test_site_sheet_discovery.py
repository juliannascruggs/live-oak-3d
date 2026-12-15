import pytest
from city_plans import classify
import outlined_survey

@pytest.mark.parametrize('title', ['SITE PLAN - LOT 314', 'PLT_PLAN-1', 'PLOT PLAN SCALE: 1" = 20\''])
def test_site_title_variants_are_discovered(title):
    assert classify(title, False)['kind'] == 'site_plan'

@pytest.mark.parametrize('title', ['SEE SITE PLAN FOR GRADE INFO', 'SITE PLAN (314) ........ AS-132', 'OVERALL SITE PLAN'])
def test_notes_index_and_community_sheet_are_not_lot_titles(title):
    assert classify(title, False)['kind'] != 'site_plan'

def test_address_mentions_do_not_compete_with_mapped_street_label():
    rows = [[('314', (2, 4)), ('OAK', (10, 4)), ('WAY', (20, 4))],
            [('OAK', (45, 85)), ('WAY', (55, 85))],
            [('ADDRESS:', (20, 160)), ('314', (50, 160)), ('OAK', (60, 160)), ('WAY', (70, 160))]]
    assert outlined_survey.standalone_street_labels(rows, 'OAK WAY') == [(50, 85)]
    assert outlined_survey.standalone_street_labels(rows[:1], 'OAK WAY') == []
