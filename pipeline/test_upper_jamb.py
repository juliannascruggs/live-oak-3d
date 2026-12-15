import json
from pathlib import Path
import pytest
from parse_plan_pdf import main


def test_herndon_bath_suite_entry_preserves_both_rooms(tmp_path):
    source = Path(__file__).resolve().parents[1]/'training/houses/803-herndon-ln/plans/803 HERNDON LN RECORD SET.pdf'
    if not source.exists():
        pytest.skip('private permit fixture unavailable')
    main(source,tmp_path)
    upper = json.loads((tmp_path/'house.json').read_text())['floors'][1]
    entry, = [o for o in upper['openings'] if o.get('open_to') == 'BATH 2']
    assert entry['width'] == pytest.approx(48.07/18, abs=.001)
    bath = next(s for s in upper['labeled_spaces'] if s['text']=='BATH 2')
    assert bath['room_id'] and sum(r['room_id'] == bath['room_id'] for r in upper['labeled_spaces'])==1
    assert upper['room_size_checks'][-1]['room_id']
