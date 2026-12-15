from noted_straight import straight_layout


def test_split_straight_layout_requires_both_sheets_and_opening():
    ground = [(u, 0, 36, .36) for u in (0,7.5,15,22.5,30,37.5)]
    upper = [(u, 0, 36, .36) for u in (16.4,22.5,*[7.5*i for i in range(4,17)])]
    sides = [(v,16.4,65,.36) for v in (0,36)] + [(v,65,122,.36) for v in (0,36)]
    got = straight_layout(ground,upper,sides,[(17,14)],[(105,14)],7.5,16)
    assert got == (0,120,0,36,16.4)
    assert straight_layout(ground,upper[:-1],sides,[(17,14)],[(105,14)],7.5,16) is None
    assert straight_layout(ground,upper,sides[:-1],[(17,14)],[(105,14)],7.5,16) is None
    assert straight_layout(ground,upper,sides,[(105,14)],[(17,14)],7.5,16) is None
