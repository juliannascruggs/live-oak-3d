import pymupdf
import pytest

from witnessed_stack import recessed_pocket_portals


@pytest.mark.parametrize('missing', [None, 'leaf', 'cheek', 'solid'])
def test_inline_pocket_requires_leaf_split_cheeks_and_open_gap(missing):
    with pymupdf.open() as doc:
        p = doc.new_page()
        for (a, b) in [((100,100),(100,110)),((104,100),(104,110)),
                       ((100,110),(104,110)),((100,131),(101,131)),
                       ((103,131),(104,131)),((100,131),(100,151)),
                       ((104,131),(104,151)),((101,131),(101,151)),((103,131),(103,151))]:
            if missing == 'cheek' and a == (103,131):
                continue
            p.draw_line(a,b,width=.36)
        if missing != 'leaf':
            for a,b in [((101.4,120),(102.6,120)),((101.4,141),(102.6,141)),
                        ((101.4,120),(101.4,141)),((102.6,120),(102.6,141))]:
                p.draw_line(a,b,width=.24)
        if missing == 'solid':
            p.draw_line((100,119),(100,130),width=.36)
        p.insert_text((93,125), '24/68', fontsize=6)
        rows = list(recessed_pocket_portals(p, 9))
        if missing:
            assert rows == []
        else:
            ((axis,lo,hi,a,b), evidence), = rows
            assert (axis,lo,hi,a,b) == (1,110,131,100,104)
            assert evidence['style'] == 'pocket'
