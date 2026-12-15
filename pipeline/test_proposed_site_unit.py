import pymupdf
from shapely.geometry import box
from scene_registration import proposed_site_unit


def fixture(label='PROPOSED 541 SF ADU', wrong=False):
    doc = pymupdf.open()
    site = doc.new_page()
    site.insert_text((112, 137), label, fontsize=6)
    ring = [(100, 100), (190, 100), (190, 172), (145, 172), (145, 208), (100, 208)]
    site.draw_polyline([*ring, ring[0]], width=.72)
    site.draw_rect((100, 320, 205, 420), width=.72)
    plan = doc.new_page()
    plan.insert_text((120, 70), 'PROPOSED GROUND FLOOR PLAN', fontsize=10)
    plan.insert_text((120, 85), '''1/4" = 1'-0"''', fontsize=10)
    outline = [(2*x, 2*y) for x,y in (ring if not wrong else [(100,100),(180,100),(180,200),(100,200)])]
    plan.draw_polyline([*outline, outline[0]], width=.72)
    return doc


def test_proposed_total_area_is_not_footprint_area():
    with fixture() as doc:
        match = proposed_site_unit(doc, doc[0], box(0,0,500,700), 9)
        assert match['reported_total_sqft'] == 541
        assert match['polygon'].area / 81 == 100
        assert match['floor_page'] == 2


def test_existing_and_shape_mismatch_do_not_pass():
    for doc in (fixture('EXISTING 541 SF ADU'), fixture(wrong=True)):
        with doc:
            assert proposed_site_unit(doc, doc[0], box(0,0,500,700), 9) is None
