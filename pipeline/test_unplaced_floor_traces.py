import json
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon

from parse_plan_pdf import main

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('record,datums,unit,targets', [
    ('4700-banister-ln/plans/RECORD SET.pdf', [10, 11], None,
     [(0, 'PORCH'), (1, 'MASTER BALCONY'), (1, 'MASTER CLOSET'), (0, 'BATH RM')]),
    ('803-herndon-ln/plans/803 HERNDON LN RECORD SET.pdf', [], None,
     [(0, 'DECK')]),
    ('4407-merle-dr/plans/4407 MERLE DR- RECORD SET.pdf', [], 'B',
     [(1, 'BALCONY'), (1, 'PRIMARY BATH')]),
])
def test_named_plan_areas_have_real_floor_at_each_source_anchor(tmp_path, record, datums, unit, targets):
    pdf = ROOT/'training/houses'/record
    if not pdf.exists():
        pytest.skip('private permit fixture unavailable')
    main(pdf, tmp_path, datum_pages=datums, unit=unit)
    floors = json.loads((tmp_path/'house.json').read_text())['floors']
    for i, text in targets:
        f = floors[i]
        rows = [r for r in f['labeled_spaces'] if r['text']==text]
        assert rows
        for l in rows:
            matches = [r for r in f['rooms'] if r['id']==l['room_id']]
            assert matches, (i, text, l)
            assert Polygon(matches[0]['poly'], matches[0].get('holes')).covers(Point(l['at']))
        if record.startswith('4700-'):
            # A same-name bath is already modeled; require the new trace too.
            trace_kind = {'PORCH': 'covered-porch-slab-edge', 'BATH RM': 'bath-wall-faces',
                          'MASTER BALCONY': 'decking-perimeter', 'MASTER CLOSET': 'closet-wall-faces'}[text]
            assert sum(r['src'] == f'pdf:p{5+i}:{trace_kind}' for r in f['rooms']) == 1
