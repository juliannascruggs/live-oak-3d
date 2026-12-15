import pymupdf

from outlined_plan import VectorInk


def test_wall_pair_is_not_created_by_square_plan_callout():
    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect((30, 30, 37.5, 37.5), width=.78)
    page.insert_text((31, 35), '45', fontsize=4)
    page.draw_rect((70, 70, 110, 74), width=.78)
    assert VectorInk(page).wall_bands(9) == [(0, 70, 110, 72, 4)]


def test_independent_faces_under_callout_are_retained():
    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect((30, 30, 37.5, 37.5), width=.78)
    page.insert_text((31, 35), '45', fontsize=4)
    for y in (30, 37.5):
        page.draw_line((20,y),(60,y),width=.78)
    assert VectorInk(page).wall_bands(9) == [(0, 20, 60, 33.75, 7.5)]
