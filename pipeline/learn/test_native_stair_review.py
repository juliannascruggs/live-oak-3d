from native_stair_review import story_rise, stair_parts, tread_pairs


def test_only_pitch_thick_pairs_between_two_exact_noses_removed():
    # y-up model; a rightward flight of four 10-inch treads.
    flight = dict(poly=[[0,0],[10/3,0],[10/3,3],[0,3]], run_dir=[1,0],steps=5)
    fake = dict(id='tread',a=[1.25,0],b=[1.25,3],t=5/6,src='pdf:p3:pairs')
    real = dict(fake,id='real',t=.42)
    beyond = dict(fake,id='extended',b=[1.25,5])
    hosted = dict(fake,id='door-host')
    assert tread_pairs([fake,real,beyond,hosted],[flight],{'door-host'}) == {'tread'}


def test_section_chain_requires_drawn_count_and_plausible_riser():
    assert story_rise(121.125, 16.75, 17, 18) == 137.875
    assert story_rise(121.125, 16.75, 17, 17) is None
    assert story_rise(121.125, 22.75, 17, 18) is None


def test_stair_requires_all_intermediate_levels_and_contiguous_parts():
    flight = ((0, 0, 9, 27), (1, 0), 0, 1)
    landing = ((9, 0, 36, 27), 2)
    assert stair_parts([flight], [landing], 3, 9)
    assert stair_parts([flight], [landing], 4, 9) is None
    assert stair_parts([flight], [((12, 0, 36, 27), 2)], 3, 9) is None
