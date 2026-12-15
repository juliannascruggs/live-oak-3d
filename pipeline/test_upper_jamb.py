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


def test_split_pocket_cap_is_required():
    from pymupdf import Point, Rect
    from permit_walk_portals import cut_measured_jamb
    def stroke(x,y,u,v):
        return {'items':[('l',Point(x,y),Point(u,v))], 'rect':Rect(x,y,u,v)}
    evidence = {1:stroke(18,10,18,11), 2:stroke(18,15,18,16),
                3:stroke(66,10,66,16), 4:stroke(-25,13,23,13)}
    for missing in (1,2,3,4,None):
        floor = {'_page':4,'_ppf':18,'_org':(0,0),'openings':[],
                 'walls':[{'id':'w','a':[0,-13/18],'b':[6,-13/18],
                           't':6/18,'src':'pdf:p5:pairs','exterior':False}]}
        ok = cut_measured_jamb(floor, {k:v for k,v in evidence.items() if k!=missing},
                               caps=((1,2),(3,)),span=(18,66),faces=(10,16),leaf=4,target='bath')
        assert ok == (missing is None)
        assert len(floor['openings']) == int(ok)
