"""Deck-board evidence can arrive as a series of separate CAD paths."""
import pymupdf
from shapely.geometry import box
from permit_floor_recovery import clear_deck_board_pairs


def test_separate_board_paths_do_not_make_solids_but_structural_faces_survive():
    doc = pymupdf.open()
    page = doc.new_page()
    for y in range(18, 118, 9):
        page.draw_line((18, y), (180, y), width=.2)
    paths = [d['seqno'] for d in page.get_drawings()]
    def floor():
        return dict(_ppf=18, openings=[], dimension_walls_rejected=[], walls=[
            dict(id='hatch', a=[1,-1.25], b=[10,-1.25], t=.5, src='pdf:p4:pairs'),
            dict(id='partial', a=[1,-1.17], b=[10,-1.17], t=.34, src='pdf:p4:pairs'),
            dict(id='structure', a=[1,-1.25], b=[10,-1.25], t=.5, src='pdf:p4:fill')])
    trace = box(1,-7,10,-1)
    baseline = floor()
    clear_deck_board_pairs(baseline, page, trace, paths)
    assert [w['id'] for w in baseline['walls']] == ['partial', 'structure']
    broken = floor()
    clear_deck_board_pairs(broken, page, trace, paths[1:])
    assert [w['id'] for w in broken['walls']] == ['hatch','partial','structure']
