import pymupdf

from auto_permit_roof import arrow_controls


def test_open_double_chevron_attaches_to_pitch_but_detached_head_does_not():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((70, 90), '10 / 12')
        page.draw_line((55, 100), (109, 100))
        # The outer chevron stops just short of the shaft's endpoint.
        for tip in (105, 108):
            page.draw_polyline([(tip-7,86),(tip,100),(tip-7,114)])
        page.insert_text((70, 190), '5 / 12')
        page.draw_line((55, 200), (109, 200))
        page.draw_polyline([(101,210),(108,224),(101,238)])
        from auto_permit_roof import text_rows
        result = arrow_controls(page.get_drawings(), list(text_rows(page)), 18)
    assert len(result)==1
    assert result[0][1]==(-10/12,0)


def test_line_only_face_requires_a_closed_cycle_and_an_internal_pitch():
    from auto_permit_roof import stroke_roof_candidates
    from shapely.geometry import Point

    with pymupdf.open() as doc:
        page = doc.new_page()
        points = [(50,50),(230,50),(230,140),(50,140)]
        for a,b in zip(points,points[1:]):
            page.draw_line(a,b,width=1)
        arrow = [(Point(100,80),(.5,0),0)]
        assert not stroke_roof_candidates(page.get_drawings(),arrow,18)
        page.draw_line(points[-1],points[0],width=1)
        assert not stroke_roof_candidates(page.get_drawings(),[],18)
        assert len(stroke_roof_candidates(page.get_drawings(),arrow,18))==1
