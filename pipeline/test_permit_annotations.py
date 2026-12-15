import pymupdf
import pytest

from parse_plan_pdf import segments, pair_walls, parse_sheet
from pathlib import Path


@pytest.mark.parametrize('axis', ['h', 'v'])
@pytest.mark.parametrize('intact', [True, False])
def test_dimension_through_aperture_is_not_a_wall_face(axis, intact):
    # Two 4-ft dimension rows cross the 4-ft gap in paired structural faces.
    # With one terminator missing the ambiguous stroke must be preserved.
    with pymupdf.open() as doc:
        page = doc.new_page()
        xy = (lambda x, y: (x, y)) if axis == 'h' else (lambda x, y: (y, x))
        for y in (100, 108):
            page.draw_line(xy(65, y), xy(100, y), width=.6)
            page.draw_line(xy(172, y), xy(205, y), width=.6)
            page.draw_line(xy(100, y), xy(172, y), width=.3)
            for x in ((100, 172) if intact else (100,)):
                page.draw_line(xy(x-2, y+2), xy(x+2, y-2), width=.3)
                page.draw_line(xy(x, y-3), xy(x, y+16), width=.3)
            page.insert_text(xy(124, y-1), '4\'-0"', fontsize=7, rotate=0 if axis == 'h' else 270)
        lines = segments(page, 18)[axis == 'v']
    spans = [(a,b) for _,a,b,_ in pair_walls(lines, 18, axis)]
    assert spans == ([(65, 100), (172, 205)] if intact else [(65, 205)])


def test_banister_dimension_chains_do_not_generate_office_suite_wall():
    path = Path(__file__).resolve().parents[1] / 'training/houses/4700-banister-ln/plans/RECORD SET.pdf'
    if not path.exists():
        pytest.skip('Private permit fixture not cached')
    with pymupdf.open(path) as doc:
        from parse_plan_pdf import garage_schedule
        floor = parse_sheet(doc[4],4,18,0,garage_schedule(doc))
    # Native PDF stations; both sides are dimension baselines with ticks.
    center = -(1055.60+1071.44)/36
    left, right = 1474.88/18, 1687.76/18
    assert not any(abs(w['a'][1]-center)<.01 and abs(w['b'][1]-center)<.01
                   and w['a'][0]<left+.02 and w['b'][0]>right-.02 for w in floor['walls'])
    assert len(floor['labels']) == 14
    assert {'OFFICE', 'BATH RM'} <= {label for room in floor['rooms'] for label in room['labels']}
