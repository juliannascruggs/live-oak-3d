import pymupdf
from shapely.geometry import box
from painted_room_faces import painted_partitions


def test_gray_wall_splits_only_when_drawn_and_inside_base_view():
    doc = pymupdf.open()
    page = doc.new_page()
    for x in (70, 220):
        page.draw_rect((x,27,x+2.7,135), color=None, fill=(.702,.702,.702))
    scope = box(3,-15,15,-3)
    walls = painted_partitions(page,(0,0),9,scope)
    assert len(walls) == 1
    assert walls[0]['a'][0] == walls[0]['b'][0]
    assert abs(walls[0]['t']-.3) < .01
    assert not painted_partitions(doc.new_page(),(0,0),9,scope)


def test_adjacent_triangles_are_a_wall_but_not_across_a_door_gap():
    doc = pymupdf.open()
    page = doc.new_page()
    for start,end in ((27,65),(92,135)):
        vertices=[(70,start),(72.7,start),(72.7,end),(70,end)]
        a,b,c,d=vertices
        path=page.new_shape()
        path.draw_polyline([a,b,c,a,c,d,a])
        path.finish(color=None,fill=(.702,.702,.702))
        path.commit()
    walls=painted_partitions(page,(0,0),9,box(3,-15,15,-3))
    assert len(walls)==2
    assert all(not min(w['a'][1],w['b'][1]) < -8 < max(w['a'][1],w['b'][1]) for w in walls)
