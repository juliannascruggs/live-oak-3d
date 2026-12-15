import pymupdf

from pantry_portal import swing_witness


def test_requires_both_full_depth_caps_and_partial_swing():
    doc = pymupdf.open()
    p = doc.new_page()
    for x in (40,61):
        p.draw_line((x,60),(x,65),width=.5)
    p.draw_line((61,60),(46,45),width=.24)
    assert not swing_witness(p,40,61,60,65)
    p.draw_polyline([(40,60),(41,54),(43,49),(47,44)],width=.24)
    assert swing_witness(p,40,61,60,65)
    assert not swing_witness(p,40,62,60,65)
