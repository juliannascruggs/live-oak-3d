from native_stair_notes import reconcile_notes

FLOOR = '16 TREADS AT 10" EACH, VERIFY\n17 RISERS AT +/- 7.40" = 125 7/8" TOTAL RISE, VERIFY'
SECTION = '17 RISERS AT 7.40"\nAT 125 7/8" TOTAL RISE'


def test_notes_need_independent_section_and_consistent_arithmetic():
    assert reconcile_notes(FLOOR, FLOOR, SECTION) == (16, 17, 10, 125.875)
    assert reconcile_notes(FLOOR, FLOOR, SECTION.replace('125','124')) is None
    assert reconcile_notes(FLOOR, FLOOR.replace('16 TREADS','15 TREADS'), SECTION) is None
    assert reconcile_notes(FLOOR, FLOOR, '') is None
    assert reconcile_notes(FLOOR, FLOOR, SECTION+'\n'+SECTION.replace('125','127')) is None
