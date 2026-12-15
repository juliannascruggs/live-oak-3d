from shapely.geometry import box
from projected_roof_tiers import anchor_by_profile


def test_matches_projected_ridge_and_eave_not_pitch_alone():
    poly=box(0,0,10,8)
    g=(.5,0)
    assert anchor_by_profile(poly,g,0,[(0,10,10,15)])==[10]
    assert anchor_by_profile(poly,g,0,[(1,11,10,15)])==[]
    assert anchor_by_profile(poly,g,0,[(0,10,10,15.5)])==[]
