import json

import pymupdf
import pytest

from parse_plan_pdf import main, scale_ppf


def test_architectural_scale_accepts_curly_quotes():
    assert scale_ppf('SCALE :: 1/4” = 1\' - 0"') == 18.0


def test_duplex_intake_outputs_separate_units(tmp_path):
    source = tmp_path / 'duplex.pdf'
    with pymupdf.open() as doc:
        for title, room in [('COMPOSITE FLOOR PLAN - DUPLEX LEVEL 1', 'GARAGE'),
                            ('UNIT A - LEVEL 1', 'OFFICE'), ('UNIT B - LEVEL 1', 'KITCHEN'),
                            ('UNIT A - LEVEL 2', 'BEDROOM'), ('UNIT B - LEVEL 2', 'BATH'),
                            ('UNIT B - LEVEL 2 ELECTRICAL', 'GARAGE')]:
            wide = title == 'UNIT A - LEVEL 1'
            page = doc.new_page(width=1200 if wide else 520, height=700 if wide else 420)
            for rect in [(60,60,360,69), (60,300,360,309), (60,69,69,300), (351,69,360,300)]:
                page.draw_rect(rect, width=.8)
            if wide:
                # A disconnected linework-heavy diagram should not outrank
                # the actual footprint with room labels inside it.
                for rect in [(550,60,1100,69),(550,550,1100,559),
                             (550,69,559,550),(1091,69,1100,550)]:
                    page.draw_rect(rect, width=.8)
                page.insert_text((200, 170), 'KITCHEN', fontsize=10)
                page.insert_text((230, 220), 'LIVING', fontsize=10)
            page.insert_text((80, 338), title, fontsize=11, fontname='hebo')
            page.insert_text((80, 355), 'SCALE :: 1/4" = 1\' - 0"', fontsize=9)
            page.insert_text((155, 150), room, fontsize=10)
        doc.save(source)
    out = tmp_path / 'out'
    main(str(source), out)
    manifest = json.loads((out / 'duplex.json').read_text())
    assert not (out/'house.json').exists()
    assert manifest['units'] == {'A': 'unit-a/house.json', 'B': 'unit-b/house.json'}
    for unit, expected in [('A', [{'OFFICE', 'KITCHEN', 'LIVING'}, {'BEDROOM'}]),
                           ('B', [{'KITCHEN'}, {'BATH'}])]:
        house = json.loads((out/manifest['units'][unit]).read_text())
        assert house['unit'] == unit
        assert all(not entry['scale_src'].startswith('ASSUMED') for entry in house['scale_log'])
        assert [{l['text'] for l in f['labels']} for f in house['floors']] == expected
    for pages in ({2, 3}, {1}):
        with pytest.raises(ValueError, match='unit'):
            main(source, tmp_path/'ambiguous', pages=pages)
    single = tmp_path / 'just-b'
    main(source, single, unit='b')
    assert json.loads((single/'house.json').read_text())['unit'] == 'B'
