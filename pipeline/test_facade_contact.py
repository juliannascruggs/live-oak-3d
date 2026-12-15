from permit_envelope import cut_assembled_glazing, trim_skin


def test_assembled_glazing_does_not_spawn_a_duplicate_pane_or_cut_return():
    floor=dict(z=10,ceiling=9,openings=[],walls=[
        dict(id='blocking-fragment',a=(0,.12),b=(4,.12),t=.25),
        dict(id='side-return',a=(0,0),b=(0,2),t=.25)])
    pane=dict(src='fixture: measured glazing',vertices=[(0,0,13),(4,0,13),(4,0,17),(0,0,17)])
    cut_assembled_glazing(floor,[pane])
    assert len(floor['openings'])==1
    cut=floor['openings'][0]
    assert (cut['wall'],cut['kind'],cut['at'],cut['width'],cut['sill'],cut['head'])==('blocking-fragment','opening',0,4,3,7)


def test_facade_splits_at_crossing_roof_heights():
    wall=dict(src='fixture: wall',vertices=[(0,0,8),(4,0,8),(4,0,16),(0,0,16)])
    a=dict(vertices=[(0,-1,10),(4,-1,14),(4,1,14),(0,1,10)])
    b=dict(vertices=[(0,-1,14),(4,-1,10),(4,1,10),(0,1,14)])
    result=list(trim_skin([wall],[a,b], require_roof=True))
    assert [r['vertices'][2] for r in result]==[(2,0,12),(4,0,10)]
