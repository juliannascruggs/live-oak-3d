import pytest


def test_mirrored_facade_requires_distinct_held_out_opening():
    from facade_stations import register_stations
    fit = [(0,900),(3,846),(6,792)]
    held = [(10,720)]
    offset,audit = register_stations(fit,held,18,-1)
    assert offset == 900
    assert audit['held_out_max_in'] == 0
    with pytest.raises(ValueError):
        register_stations(fit,[(10,724)],18,-1)
    with pytest.raises(ValueError):
        register_stations(fit,[(3,846)],18,-1)
