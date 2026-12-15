from scan_answer_key import room_labels
from outlined_reader import without_notes


def test_numbered_column_filters_clipped_notes_but_retains_outside_room():
    labels = room_labels([('PANTRY W',(933,127,960,133)),('GARAGES',(933,481,959,487)),
                          ('LAUNDRY',(831,393,867,400)),('PANTRY',(892,127,920,133))])
    reading = [(f'{n}. DETAIL - REFER TO INTERIOR ELEVATIONS', (923,y,1083,y+5))
               for n,y in [(7,114),(9,128),(10,135),(54,467),(55,482)]]
    kept, rejected = without_notes(labels, reading)
    assert [x['text'] for x in kept] == ['LAUNDRY','PANTRY']
    assert [x['text'] for x in rejected] == ['PANTRY W','GARAGES']


def test_isolated_numbers_do_not_exclude_rooms():
    labels = room_labels([('PANTRY',(933,127,960,133))])
    kept, rejected = without_notes(labels, [('9. DETAIL',(923,128,950,133))])
    assert kept == labels and not rejected
