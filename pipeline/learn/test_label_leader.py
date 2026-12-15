from named_recess import leader_endpoint


def test_external_label_requires_unique_drawn_leader_and_wall_crossing():
    label = dict(at=(10, 11), bbox_px=(8, 10, 12, 12))
    axes = ([(12.1, 11, 18, .03)], [])
    assert leader_endpoint(label, axes, (15, 8, 24, 16), 1) == (18, 12.1)
    assert leader_endpoint(label, ([], []), (15, 8, 24, 16), 1) is None
    assert leader_endpoint(label, (axes[0]+[(12.1, 11, 19, .03)], []), (15, 8, 24, 16), 1) is None
