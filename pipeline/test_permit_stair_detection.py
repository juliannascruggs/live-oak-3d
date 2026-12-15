import pytest
from parse_plan_pdf import tread_runs


@pytest.mark.parametrize('ppf', [9,18,36])
def test_duplicate_detail_ink_does_not_split_real_tread_bank(ppf):
    stations = [ppf * (10 + i * 10/12) for i in range(18)]
    treads = [(x, 2*ppf, 5.2*ppf, .45) for x in stations]
    # Same-width cut/annotation marks interleaved with true treads.
    clutter = [(x+.18*ppf, 2*ppf, 5.2*ppf, 1.4) for x in stations[3:8]]
    clutter += [(x+.24*ppf, 2*ppf, 5.2*ppf, .45) for x in stations[8:14]]
    assert ('h', [r[:3] for r in treads]) in tread_runs(treads + clutter, [], ppf)


def test_irregular_parallel_stripes_are_not_a_tread_bank():
    # All individual gaps were accepted by the former min/max detector.
    stripes=[(x,35,92,.45) for x in (10, 24, 41, 55, 73, 87, 105, 119)]
    assert not tread_runs(stripes, [], 18)


@pytest.mark.parametrize(('page_index', 'axis', 'count', 'station'), [(7,'h',19,915.7), (10,'v',15,922.3)])
def test_duplex_tread_ink_is_recovered_without_inventing_a_connection(page_index, axis, count, station):
    from pathlib import Path
    import pymupdf
    from parse_plan_pdf import parse_sheet

    path = Path(__file__).resolve().parents[1] / 'training/houses/4407-merle-dr/plans/4407 MERLE DR- RECORD SET.pdf'
    if not path.exists():
        pytest.skip('Private permit fixture not cached')
    with pymupdf.open(path) as doc:
        floor = parse_sheet(doc[page_index], page_index, 18, (page_index-7)%2, (),
                            unit='A' if page_index == 7 else 'B')
    assert any(c['axis']==axis and len(c['stations_pt'])==count and
               abs(c['stations_pt'][0][0]-station)<.15 for c in floor['stair_candidates'])
    assert not any(s.get('run_dir') for s in floor['stairs'])
