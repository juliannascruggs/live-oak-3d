"""Verify the actual Herndon south door, not a gap cut through the deck wall."""
import json
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon
from parse_plan_pdf import main

ROOT = Path(__file__).resolve().parents[1]


def test_south_deck_uses_drawn_swing_and_site_plan_datum(tmp_path):
    pdf = ROOT/'training/houses/803-herndon-ln/plans/803 HERNDON LN RECORD SET.pdf'
    if not pdf.is_file():
        pytest.skip('local permit record set not cached')
    main(str(pdf), str(tmp_path))
    ground = json.loads((tmp_path/'house.json').read_text())['floors'][0]
    doors = [o for o in ground['openings'] if o.get('open_to') == 'SOUTH DECK']
    assert len(doors) == 1, 'drawn and already parsed south-deck swing was not staged open'
    door, = doors
    assert door['kind'] == 'door' and door['src'] == 'pdf:p4:swing+jambs'
    # The porch-side door swings east into the porch. The separate door
    # at the raised hall is not the at-grade access.
    assert door['width'] == pytest.approx(54.08/18, abs=.002)
    assert door['open_angle_deg'] == 90
    deck, = [r for r in ground['rooms'] if r['src'].endswith(':south-deck-board-terminations')]
    assert deck['floor_offset'] == -.25
    floor = Polygon(deck['poly'],deck.get('holes',[]))
    # In native plan coordinates, one board strip behind the threshold and
    # one near the label, rather than the old separated slivers.
    for x,y in [(1272.9,1140), (1290,1258)]:
        assert floor.covers(Point((x-724.09)/18,(1403.33-y)/18))
    from shapely.geometry import LineString
    host = next(w for w in ground['walls'] if w['id']==door['wall'])
    x,y = LineString([host['a'],host['b']]).interpolate(door['at']+door['width']/2).coords[0]
    probe = LineString([(x-.85,y),(x+.5,y)])
    assert not any(w is not host and probe.intersects(
        LineString([w['a'],w['b']]).buffer(w['t']/2,cap_style='flat')) for w in ground['walls'])


def test_portal_edge_trim_preserves_structure_and_jamb_returns():
    from copy import deepcopy
    from permit_walk_portals import trim_portal_edge_pair
    host = dict(id='door', a=[0,4], b=[0,1], t=.6)
    edge = dict(id='edge', a=[-.5,5], b=[-.5,0], t=.4, src='pdf:p4:pairs')
    structure = dict(edge,id='solid',src='pdf:p4:fill')
    door = dict(wall='door',at=0,width=3)
    original = dict(_ppf=18,_org=(0,0),walls=[host,edge,structure],openings=[door])
    missing_face = deepcopy(original)
    trim_portal_edge_pair(missing_face, host, door, pair_faces=(-12.6,-4))
    assert missing_face == original
    trim_portal_edge_pair(original, host, door, pair_faces=(-12.6,-5.4))
    assert original['walls'][:2] == [host,structure]
    assert [(w['a'][1],w['b'][1]) for w in original['walls'][2:]] == [(1,0),(5,4)]
