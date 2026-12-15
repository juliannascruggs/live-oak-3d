import pymupdf
from native_discovery import discover_native


def plans(*titles):
    doc = pymupdf.open()
    for title in titles:
        p = doc.new_page()
        p.insert_text((30, 50), 'KITCHEN\nBATH 2\nBEDROOM 3\n' + title)
        for x in range(30):
            p.draw_line((20+x, 200), (20+x, 350))
    return doc


def test_permit_sheet_beats_presentation_and_ordinal_level_titles_work():
    with plans('FIRST FLOOR PLAN @ E-70', 'FIRST FLOOR PLAN @ E-70 FOR PERMIT',
               '2ND LEVEL FLOOR PLAN') as d:
        selected, _ = discover_native(d)
    assert [(s['page'],s['level']) for s in selected] == [(2,1),(3,2)]


def test_competing_permit_sheets_and_cover_are_not_guessed():
    with plans('FIRST FLOOR PLAN FOR PERMIT @ E-70', 'FIRST FLOOR PLAN FOR PERMIT @ E-90',
               'SHEET INDEX\n2ND LEVEL FLOOR PLAN', 'FIRST LEVEL FLOOR PLAN\nSECOND LEVEL FLOOR PLAN') as d:
        selected, _ = discover_native(d)
    assert selected == []


def test_variant_mismatch_does_not_mix_stories():
    with plans('FIRST FLOOR PLAN FOR PERMIT @ E-70', 'SECOND FLOOR PLAN FOR PERMIT @ E-90') as d:
        selected, _ = discover_native(d)
    assert selected == []
