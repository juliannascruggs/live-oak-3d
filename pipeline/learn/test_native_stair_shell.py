from shapely.geometry import Point, box

from native_stair_shell import recover_shell


def test_recovers_enclosed_wing_not_detached_ink():
    # Two strokes stop short around the same wing. The existing polygon
    # is the retained portion of a drawing, not permission to fill a void.
    edges = [(0,0,8,0),(0,0,0,10),(0,10,8,10),(11,10,20,10),
             (20,10,20,0),(20,0,11,0),(40,40,55,40)]
    walls = [dict(a=[x,y],b=[u,v],t=.5) for x,y,u,v in edges]
    old = box(0,0,8,10)
    recovered = recover_shell(old,walls,[Point(15,5)],None)
    assert recovered.covers(Point(15,5)) and not recovered.covers(Point(45,40))
    assert recover_shell(old,walls[:3],[Point(15,5)],None).equals(old)
