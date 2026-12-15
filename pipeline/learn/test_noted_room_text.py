import pymupdf

from noted_room_text import native_room_labels, room_name


def test_lowercase_and_abbreviated_room_titles_but_not_notes():
    assert [room_name(t) for t in ('family rm.', 'pr. bath', 'laun', 'pdr', 'ba 2')] == [
        'living', 'bath', 'laundry', 'powder', 'bath']
    assert all(room_name(t) is None for t in ('family rm. door', 'see optional deluxe o. bath',
                                              'garages to be vented', 'study wall above'))


def test_base_room_titles_not_stacked_option_callouts():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((100, 100), 'primary suite\nwic #1\ncl.\nentry', fontsize=9)
    page.insert_text((300, 100), 'SEE OPTIONAL\nDELUXE O. BATH\nAT SHEET A1.2', fontsize=9)
    page.insert_text((300, 160), 'ALT: BEDROOM 3\nPOWDER IF SELECTED', fontsize=9)
    page.insert_text((350, 220), 'SEE OPTIONAL\nBATH\nAT SHEET A1.2', fontsize=9)
    page.insert_text((100, 220), 'bath', fontsize=9)
    assert [l['text'] for l in native_room_labels(page,(0,0),9)] == [
        'primary suite', 'wic #1', 'cl.', 'entry', 'bath']
