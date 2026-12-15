import pymupdf

from permit_annotations import dimension_masks


def test_only_white_dimension_backings_are_identified():
    doc = pymupdf.open()
    page = doc.new_page()
    for y, text, fill in [(50, "10' - 8 1/4\"", (1, 1, 1)), (80, "10' - 8 1/4\"", (.6,.6,.6)),
                          (110, 'DINING', (1, 1, 1)), (140, "10' - 8 1/4\"", (1, 1, 1))]:
        page.draw_rect(pymupdf.Rect(50,y,115,y+8), color=None, fill=fill)
        page.insert_text((53,y+6 if y != 140 else y+20),text,fontsize=7)
    assert [tuple(r) for r in dimension_masks(page)] == [(50,50,115,58)]
