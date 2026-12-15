import pymupdf

from parse_plan_pdf import classify_room


def plan_room_lines(page):
    import parse_plan_pdf
    return getattr(parse_plan_pdf, 'plan_room_lines', lambda _: [])(page)


def test_compact_titles_are_complete_tokens_not_note_fragments():
    for label, kind in {'MSTR':'bedroom', 'BDRM':'bedroom', 'W.I.C.':'closet', 'PWDR':'powder',
                        'LNDRY':'laundry', 'MECH':'other', 'PANT':'other', 'CLO':'closet',
                        'CLST':'closet', 'TLT':'bath', 'RR':'bath', 'PRIMARY RR':'bath'}.items():
        assert classify_room(label) == kind, label
    assert classify_room('MECH LEGEND') is None
    assert classify_room('MECH. PLATFORM') is None
    assert classify_room('RR SUPPLY') is None
    assert classify_room('SEE PRIMARY RR') is None


def test_stacked_title_requires_alignment_and_emits_one_anchor():
    with pymupdf.open() as doc:
        page = doc.new_page()
        for text, x, y in [('FRONT', 20, 20), ('PORCH', 19, 34), ('PRIMARY', 80, 20),
                           ('CLST', 91, 34), ('REAR', 200, 20), ('PORCH', 250, 34)]:
            page.insert_text((x,y),text)
        names = [t for t, _, _ in plan_room_lines(page)]
        assert names.count('FRONT PORCH') == 1
        assert names.count('PRIMARY CLST') == 1
        assert names.count('PORCH') == 1
        assert 'REAR PORCH' not in names
