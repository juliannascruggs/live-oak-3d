import json
from pathlib import Path

import pytest

from parse_plan_pdf import main


def test_banister_three_panel_slider_and_deck_support(tmp_path):
    pdf = Path(__file__).resolve().parents[1]/'training/houses/4700-banister-ln/plans/RECORD SET.pdf'
    if not pdf.exists():
        pytest.skip('private permit fixture unavailable')
    main(pdf, tmp_path, datum_pages=(10,11))
    floor = json.loads((tmp_path/'house.json').read_text())['floors'][1]
    balcony = next(r for r in floor['rooms'] if 'MASTER BALCONY' in r['labels'])
    # Independent board field: 185.5 by 464 pt (about 266 sf); the
    # traced clear deck excludes the perimeter and adjoining structure.
    assert balcony['area_sf'] == pytest.approx(266, abs=27)
    assert balcony['labels'] == ['MASTER BALCONY']
    portal = next(o for o in floor['openings'] if o.get('open_to') == 'MASTER BALCONY')
    assert portal['width'] == pytest.approx(4, abs=.02)
    assert sum(o['width'] for o in floor['openings'] if o['wall']==portal['wall']) == pytest.approx(12, abs=.02)
