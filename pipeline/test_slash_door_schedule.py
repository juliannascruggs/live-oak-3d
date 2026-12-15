import pymupdf

from parse_plan_pdf import garage_schedule, segments, tagged_portals


def test_double_swing_needs_both_leaves_and_measured_jambs():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((117, 110), '103')
        for a,b in [((70,120),(100,120)), ((70,128),(100,128)),
                    ((208,120),(238,120)), ((208,128),(238,128)),
                    ((100,120),(100,128)), ((208,120),(208,128))]:
            page.draw_line(a,b,width=1.4)
        for a,b,c,d in [((100,66),(130,66),(154,90),(154,120)),
                        ((208,66),(178,66),(154,90),(154,120))]:
            page.draw_bezier(a,b,c,d,width=.96)
        entry = dict(tag='103', width=6., head=9., style='double-swing',
                     schedule_layout='slash-columns', src='pdf:p1:door-schedule')
        def matches():
            h,v,*_ = segments(page,18,keep_annotations=True)
            return list(tagged_portals(page,h,v,18,[entry]))
        assert [span for span, _ in matches()] == [(0,100,208,120,128)]
        page.add_redact_annot(pymupdf.Rect(185,62,218,117))
        page.apply_redactions(graphics=2)
        assert not matches()


def test_native_slash_schedule_requires_column_header_and_unique_rows():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((30, 30), 'DOOR SCHEDULE')
        for x, value in zip((30, 110, 190, 270, 350), ('DR NO.', 'WIDTH', 'HEIGHT', 'SWING', 'ROOM DESCRIPTION')):
            page.insert_text((x, 60), value)
        for y, row in [(80, ('109', '2/6', '8/0', 'PKT', 'POCKET @ PANTRY')),
                       (100, ('110', '12/0', '9/0', 'SLD', 'SLIDING DOOR')),
                       (120, ('111', '2/12', '8/0', 'LH', 'CLOSET')),
                       (140, ('112', '2/6', '8/0', 'LH', 'BEDROOM')),
                       (160, ('112', '3/0', '8/0', 'LH', 'BEDROOM')),
                       (340, ('200', '2/8', '8/0', 'LH', 'UNRELATED TABLE'))]:
            for x, value in zip((30, 110, 190, 270, 350), row):
                page.insert_text((x, y), value)
        rows = {r['tag']: r for r in garage_schedule(doc)}
        assert set(rows) == {'109', '110'}
        assert rows['109']['width'] == 2.5 and rows['109']['style'] == 'pocket'
        assert rows['110']['head'] == 9 and rows['110']['style'] == 'slider'
        page.add_redact_annot(pymupdf.Rect(260, 40, 322, 65))
        page.apply_redactions()
        assert not garage_schedule(doc)
