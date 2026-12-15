"""Two-sheet staircase counts must not come from the story height."""
from permit_stairs import split_stations


def test_split_banks_dedupe_overlap_and_end_at_finished_floor():
    result = split_stations([100, 110, 120, 130], [90, 100, 110, 120], 30, 10, .1)
    assert result == ([100, 110, 120, 130, 140, 150], [4, 2, 2])


def test_missing_or_wrongly_registered_nose_is_not_filled_in():
    assert split_stations([100, 110, 120], [90, 100, 110], -50, 10, .1) is None
    assert split_stations([100, 110, 120], [90, 100, 110], -32, 10, .1) is None
