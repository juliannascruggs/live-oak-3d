"""Two-sheet staircase counts must not come from the story height."""
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from permit_stairs import preview_cap_faces, split_stations


def test_preview_cap_clips_a_cut_that_crosses_the_outline():
    outline = box(0, 0, 10, 10)
    cut = box(4, -2, 6, 12)
    openings = [dict(poly=list(cut.exterior.coords), src='pdf:p2:stair-cut')]
    faces = preview_cap_faces(list(outline.exterior.coords), openings)
    result = unary_union([Polygon(p['poly'], p['holes']) for p in faces])
    assert len(faces) == 2
    assert result.equals(outline.difference(cut))
    assert preview_cap_faces(list(outline.exterior.coords), []) is None


def test_split_banks_dedupe_overlap_and_end_at_finished_floor():
    result = split_stations([100, 110, 120, 130], [90, 100, 110, 120], 30, 10, .1)
    assert result == ([100, 110, 120, 130, 140, 150], [4, 2, 2])


def test_missing_or_wrongly_registered_nose_is_not_filled_in():
    assert split_stations([100, 110, 120], [90, 100, 110], -50, 10, .1) is None
    assert split_stations([100, 110, 120], [90, 100, 110], -32, 10, .1) is None
