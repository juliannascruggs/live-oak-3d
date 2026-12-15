from first_failure import route_evidence


def route(heights=(0, 2, 5, 10), **kw):
    return dict(status='PASS', reached=2, total=2, first_w_ft=5,
                unreached_labels=[], spawn=[0,0,0], rooms=[dict(level=1,
                    feet=[3,10,0], path=[[i,y,0] for i,y in enumerate(heights)])]) | kw


def test_single_story_pass_without_stairs():
    assert route_evidence(route(rooms=[]), story_heights=[0])['strict_verified']


def test_multi_story_needs_path_to_ground_and_upper_datum():
    assert route_evidence(route(), story_heights=[0,10])['strict_verified']
    assert not route_evidence(route((2,3,4,10)), story_heights=[0,10])['strict_verified']
    assert not route_evidence(route((0,1,2,3)), story_heights=[0,10])['strict_verified']


def test_labels_and_failed_browser_exit_cannot_be_counted():
    assert not route_evidence(route(status='FAIL'), story_heights=[0,10])['strict_verified']
    assert not route_evidence(route(unreached_labels=[{}]), story_heights=[0,10])['strict_verified']
