from pathlib import Path

import pymupdf
import pytest

from noted_turn import turn_layout
from parse_plan_pdf import segments
from permit_stairs import terminal_markers

CORPUS = Path(__file__).resolve().parents[1] / 'corpus/data'


@pytest.mark.parametrize('number,kind,platforms', [
    (4501, 'quarter', 1), (4609, 'quarter', 1), (4620, 'quarter', 1),
    (4513, 'return', 1), (4521, 'return', 2), (4613, 'return', 2), (4704, 'return', 2),
])
def test_noted_turn_requires_both_direction_marks_and_a_landing(number, kind, platforms):
    pdf = CORPUS / f'{number}-tumalo-dr/city/permit_plans.pdf'
    if not pdf.exists():
        pytest.skip('private permit corpus not cached')
    with pymupdf.open(pdf) as doc:
        ground, upper = [segments(doc[i],9)[:2] for i in (7,9)]
        up, down = terminal_markers(doc[7],'UP'), terminal_markers(doc[9],'DN')
    layout = turn_layout(ground,upper,up,down,7.5,16)
    assert layout is not None and layout['kind'] == kind
    assert len(layout['landings']) == platforms
    first, second = layout['flights']
    assert first[2] + second[2] + platforms == 16
    assert [step for _, step in layout['landings']] == list(range(first[2]+1, first[2]+1+platforms))
    assert sum(a*b for a,b in zip(first[1], second[1])) == (0 if kind == 'quarter' else -1)
    assert turn_layout(ground,upper,down,up,7.5,16) is None
    assert turn_layout(ground,upper,up,[(y,x) for x,y in down],7.5,16) is None
    # Erase the independently drawn outer landing boundary while retaining the banks.
    axis, station = layout['far_edge']
    broken = [list(v) for v in upper]
    broken[axis] = [r for r in broken[axis] if abs(r[0]-station)>.3]
    assert turn_layout(ground,broken,up,down,7.5,16) is None
