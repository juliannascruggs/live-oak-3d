"""Independent known-length vector sheets for the Austin scale reader."""
import pymupdf
import pytest

from native_scale import check


def plan(x=9, y=9, missing=False, contradiction=False):
    doc = pymupdf.open()
    page = doc.new_page(width=800, height=700)
    for axis, ppf in enumerate((x, y)):
        for i, (start, length) in enumerate(((100, 20.5), (300, 22.25), (520, 10))):
            line = (100 if not axis else 70) + 32*i
            end = start+ppf*length
            def pt(a, b):
                return (a, b) if not axis else (b, a)
            page.draw_line(pt(start-2,line), pt(end+2,line), width=.24)
            for u in (start, end):
                if missing and axis:
                    continue
                page.draw_line(pt(u,line), pt(u-1.7,line+1.7), width=.48)
                page.draw_line(pt(u,line), pt(u+1.7,line-1.7), width=.48)
                page.draw_line(pt(u,line), pt(u,line+4), width=.24)
            text = ('20\' - 6"', '22\'-3"', '10\'-0"')[i]
            if contradiction and i == 1 and axis:
                text = '23\'-3"'
            mid=(start+end)/2
            width=pymupdf.get_text_length(text, fontsize=6)
            page.insert_text(pt(mid-width/2,line-2) if not axis else pt(mid+width/2,line-2),
                             text, fontsize=6, rotate=90*axis)
    return doc, page


def test_matches_both_axes_at_ticks_not_line_ends():
    doc, page = plan()
    with doc:
        result = check(page, 9, True)
        assert result['status'] == 'PASS'
        assert len(result['controls']) == 6
        assert result['pt_per_ft'] == pytest.approx(9, abs=.001)
        assert result['controls'][0]['endpoints_pt'] == [[100,100],[284.5,100]]


@pytest.mark.parametrize('vertical,expected', [(9,'PASS'), (9.25,'UNKNOWN')])
def test_filled_slashes_and_overall_dimension_caption(vertical, expected):
    doc = pymupdf.open()
    with doc:
        page = doc.new_page(width=900,height=800)
        for axis,ppf in enumerate((9,vertical)):
            for station,feet in [(130,34),(230,38)]:
                pt = lambda a,b: (b,a) if axis else (a,b)
                start,end = 300,300+feet*ppf
                page.draw_line(pt(start-1.08,station),pt(end+1.08,station),width=.12)
                for u in (start,end):
                    page.draw_line(pt(u,station-1.08),pt(u,station+15),width=.12)
                    shape=page.new_shape()
                    shape.draw_polyline([pt(u-1.85,station+1.5),pt(u+1.5,station-1.85),
                                         pt(u+1.85,station-1.5),pt(u-1.5,station+1.85)])
                    shape.finish(color=(0,0,0),fill=(0,0,0),width=0,closePath=True)
                    shape.commit()
                txt=f'{feet}\'-0" OVERALL DIMENSION'
                mid=(start+end)/2; half=pymupdf.get_text_length(txt,fontsize=5)/2
                page.insert_text(pt(mid+half if axis else mid-half,station-2),txt,fontsize=5,rotate=90*axis)
        result=check(page,9,True)
        assert result['status']==expected
        assert len(result['controls'])==4


def test_printed_scale_conflict_is_not_accepted_as_resize():
    doc, page = plan()
    with doc:
        result = check(page, 18, True)
        assert result['status'] == 'UNKNOWN'
        assert result['nominal_pt_per_ft'] == 18


def test_missing_legend_can_be_replaced_by_redundant_exact_measurements():
    doc, page = plan()
    with doc:
        result = check(page, 18, False)
        assert result['status'] == 'PASS' and result['pt_per_ft'] == 9
        assert result['basis'] == 'dimension-only'


@pytest.mark.parametrize('kwargs', [{'y':9.2}, {'missing':True}, {'contradiction':True}])
def test_does_not_use_scale_to_find_agreeable_marks(kwargs):
    doc, page = plan(**kwargs)
    with doc:
        assert check(page, 9, True)['status'] == 'UNKNOWN'
