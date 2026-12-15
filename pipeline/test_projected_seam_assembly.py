import pytest
from shapely.geometry import box, LineString


def test_projected_seams_propagate_only_when_explicitly_continuous():
    from projected_roof_tiers import assemble_projected_planes
    cells = [(box(0, 0, 4, 3), (.25, 0)), (box(4, 0, 8, 3), (-.25, 0))]
    ridge = LineString([(4, 0), (4, 3)])
    solved = assemble_projected_planes(cells, {0: 10}, [ridge], box(0, 0, 8, 3))
    assert solved == pytest.approx({0: 10, 1: 12})
    with pytest.raises(ValueError, match='unanchored'):
        assemble_projected_planes(cells, {0: 10}, [], box(0, 0, 8, 3))
    with pytest.raises(ValueError, match='height'):
        assemble_projected_planes(cells, {0: 10, 1: 13}, [ridge], box(0, 0, 8, 3))
    with pytest.raises(ValueError, match='pitch'):
        assemble_projected_planes([cells[0], (cells[1][0], (0, -.25))], {0: 10}, [ridge], box(0, 0, 8, 3))
    with pytest.raises(ValueError, match='coverage'):
        assemble_projected_planes(cells[:1], {0: 10}, [], box(0, 0, 8, 3))
    # Move an otherwise continuous neighbor up six inches; the anchor keeps
    # the solver from masking that displaced plane by snapping it back.
    with pytest.raises(ValueError, match='height'):
        assemble_projected_planes(cells, {0: 10, 1: 12.5}, [ridge], box(0, 0, 8, 3))
    # Reverse the second plane's pitch but keep its measured eave station
    # (x=8, z=10). Seam direction alone cannot detect this mutation.
    with pytest.raises(ValueError, match='height'):
        assemble_projected_planes([cells[0], (cells[1][0], (.25, 0))],
                                  {0: 10, 1: 8}, [ridge], box(0, 0, 8, 3))
