from noted_room_text import room_name


def test_lowercase_and_abbreviated_room_titles_but_not_notes():
    assert [room_name(t) for t in ('family rm.', 'pr. bath', 'laun', 'pdr', 'ba 2')] == [
        'living', 'bath', 'laundry', 'powder', 'bath']
    assert all(room_name(t) is None for t in ('family rm. door', 'see optional deluxe o. bath',
                                              'garages to be vented', 'study wall above'))
