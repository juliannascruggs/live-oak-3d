from shapely.geometry import box

from noted_turn import interior_ink_pairs


def test_terminal_rise_requires_every_interval_and_platform():
    from noted_turn import reaches_datum
    flights = [{'base_step': 0, 'steps': 9}, {'base_step': 10, 'steps': 7}]
    landings = [{'step': 9}, {'step': 10}]
    assert reaches_datum(flights, landings, 17, 125.875 / 17, 125.875)
    assert not reaches_datum([flights[0], flights[1] | {'steps': 6}], landings, 17, 125.875 / 17, 125.875)
    assert not reaches_datum(flights, landings[:1], 17, 125.875 / 17, 125.875)
    assert not reaches_datum(flights, landings, 17, 125.875 / 17, 126.4)


def test_turn_clearance_does_not_convert_stair_strokes_to_walls():
    flight = dict(poly=list(box(0, 0, 5, 4).exterior.coords)[:-1], run_dir=[1, 0], steps=7)
    def wall(id, a, b, t):
        return dict(id=id, a=a, b=b, t=t, src='pdf:p10:pairs', exterior=False)
    terminal = wall('terminal', [5-5/12, .3], [5-5/12, 3.7], 5/6)
    partial = wall('partial', [2.5-5/12, 1.5], [2.5-5/12, 3.7], 5/6)
    divider = wall('divider', [-4, 2], [0, 2], .65)
    sides = [(list(box(-4, 0, 0, 2).exterior.coords)[:-1], 9),
             (list(box(-4, 2, 0, 4).exterior.coords)[:-1], 10)]
    assert interior_ink_pairs([terminal, partial, divider], [flight], {'terminal'}, [], [], sides) == {'partial', 'divider'}
    assert interior_ink_pairs([terminal, partial, divider], [flight], set(),
                              [box(-4, 1.66, 0, 2.34)], [], sides) == {'terminal', 'partial'}
