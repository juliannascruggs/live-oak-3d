from shapely.geometry import box

from noted_turn import interior_ink_pairs


def test_reject_internal_nosing_and_arrow_pairs_but_not_structural_or_protected_walls():
    flight = dict(poly=list(box(0,0,5,4).exterior.coords)[:-1], run_dir=[1,0], steps=7)
    def wall(id, a, b, t):
        return dict(id=id,a=a,b=b,t=t,src='pdf:p10:pairs',exterior=False)
    nosing = wall('nosing',[.417,0],[.417,4],.833)
    arrow = wall('arrow',[2.7,2],[4.7,2],.6)
    supported = wall('supported',[2.083,0],[2.083,4],.833)
    side = wall('side',[0,0],[5,0],.3)
    assert interior_ink_pairs([nosing,arrow,supported,side], [flight], set(),
                              [box(1.65,0,2.5,4)], [(3,2)]) == {'nosing','arrow'}
    assert interior_ink_pairs([nosing,arrow], [flight], {'nosing'}, [], []) == set()
