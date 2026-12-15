from pathlib import Path

import pymupdf
import pytest

from parse_plan_pdf import apply_story_datums, measured_plan_scale


def test_dimension_witnesses_override_wrong_title_scale_on_both_axes():
    with pymupdf.open() as doc:
        pg = doc.new_page()
        for axis in (0, 1):
            tx = lambda x,y: (x,y) if axis == 0 else (y+230,x)
            for offset in (0, 40):
                y = 100+offset
                end = 250+offset
                pg.draw_line(tx(70,y),tx(end,y))
                for x in (70,end):
                    pg.draw_line(tx(x,y-7),tx(x,y+8))
                    pg.draw_line(tx(x-2,y-2),tx(x+2,y+2))
                pg.insert_text(tx(143,y-3), f"{(end-70)//9}' - {round((end-70)%9/9*12)}\"", fontsize=7, rotate=0 if axis==0 else 270)
        ppf, evidence = measured_plan_scale(pg,18)
        assert ppf == 9
        assert [len(evidence[a]) for a in ('h','v')] == [2,2]
        # A sheet with just one corroborated axis cannot set the scale.
        pg2 = doc.new_page()
        pg2.insert_text((80,100), '20\' - 0"')
        assert measured_plan_scale(pg2,18) == (18,{})


def test_floor_levels_read_relative_and_absolute_elevation_annotations():
    with pymupdf.open() as doc:
        pg=doc.new_page()
        pg.insert_text((40,120), "LEVEL 2\n11' - 6\"")
        pg.insert_text((40,260), "LEVEL 1\n540' - 0\"")
        floors = [dict(z=0,ceiling=9),dict(z=9.5,ceiling=9)]
        apply_story_datums(doc,floors,[])
        assert floors[1]['z']==11.5
        pg2=doc.new_page()
        pg2.insert_text((40,120), "LEVEL 2\n550' - 10\"")
        pg2.insert_text((40,260), "LEVEL 1\n540' - 0\"")
        apply_story_datums(doc,floors,[2])
        assert floors[1]['z']==pytest.approx(10+10/12,abs=.0001)


def test_finished_leaf_offsets_do_not_hide_structural_jambs():
    from parse_plan_pdf import swing_jambs
    rect = pymupdf.Rect(102, 159, 148, 205)
    jambs = [(100,154,159,2),(148,154,159,2)]
    faces = [(y,a,b,2) for y in (154,159) for a,b in ((65,100),(148,190))]
    assert swing_jambs(rect,faces,jambs,18,finish_offset=True) == (0,100,148,154,159)
    assert swing_jambs(rect,faces,jambs[:1],18,finish_offset=True) is None


def test_straight_flight_uses_upper_exit_and_marked_void_not_bank_bounds():
    from permit_stairs import straight_stair
    from shapely.geometry import Polygon
    low = [(20 + 15*i, 40, 97) for i in range(19)]
    high = [(100 + 15*i, 60, 117) for i in range(15)]
    ground = dict(level=0,z=0,_page=0,_ppf=18,
                  _stair_ink=dict(runs=[('h',low)],up=[(70,292)]))
    top = dict(level=1,z=11.6667,datum_src='pdf:p3',_page=1,_ppf=18,
               _stair_ink=dict(runs=[('h',high)],down=[(80,101)],
                               axes={'h': ([], [(60,100,355,.6),(117,100,355,.6)])},
                               breaks=[('h', 310, 327, 60, 117)]))
    stair, offset = straight_stair(ground,top)
    assert stair['risers'] == 19 and stair['flights'][0]['run_dir'] == [0,1]
    assert offset == pytest.approx((-20/18,80/18))
    assert Polygon(stair['poly']).area == pytest.approx(57*227/18**2,abs=.01)
    assert straight_stair(ground,dict(top,datum_src=None)) is None
    assert straight_stair(ground,dict(top,_stair_ink=dict(top['_stair_ink'],breaks=[]))) is None
    assert straight_stair(ground,dict(top,_stair_ink=dict(top['_stair_ink'],down=[(80,306)]))) is None


def test_duplex_a_registers_native_stair_and_preserves_upper_floor(tmp_path):
    import json
    from parse_plan_pdf import main
    from shapely.geometry import Polygon
    path = Path(__file__).resolve().parents[1] / 'training/houses/4407-merle-dr/plans/4407 MERLE DR- RECORD SET.pdf'
    if not path.exists():
        pytest.skip('private fixture unavailable')
    main(path,tmp_path,unit='A')
    ground, top = json.loads((tmp_path/'house.json').read_text())['floors']
    stair, = ground['stairs']
    assert stair['risers']==19 and top['z']==pytest.approx(11+8/12,abs=.001)
    opening, = top['stair_openings']
    hole = Polygon(opening['poly'])
    assert all(hole.intersection(Polygon(r['poly'],r.get('holes',[]))).area<.01 for r in top['rooms'])
    assert len(ground['labels']) >= 9 and 'provisional' in ground['outline_src']


@pytest.mark.parametrize('ppf', [9, 18, 36])
def test_extraction_preserves_wall_thickness_jambs_at_any_pdf_scale(ppf):
    from parse_plan_pdf import segments, swing_jambs
    with pymupdf.open() as doc:
        page = doc.new_page()
        xy = lambda x, y: ((x+5)*ppf, (y+5)*ppf)
        for x in (0, 3):
            page.draw_line(xy(x, 0), xy(x, .32), width=.02*ppf)
        for y in (0, .32):
            for a, b in ((-3, 0), (3, 6)):
                page.draw_line(xy(a, y), xy(b, y), width=.02*ppf)
        page.draw_line(xy(1, 0), xy(1, .12), width=.02*ppf)
        h, v, *_ = segments(page, ppf)
        assert len(v) == 2  # drafting ticks never qualify as cross-wall jambs
        rect = pymupdf.Rect(*xy(0, -3), *xy(3, 0))
        match = swing_jambs(rect, h, v, ppf)
        assert match is not None and (match[2]-match[1])/ppf == pytest.approx(3)


@pytest.mark.parametrize('ppf', [9, 18])
def test_structural_gap_needs_four_returns_and_open_band(ppf):
    from parse_plan_pdf import structural_gaps
    face = [(c*ppf,a*ppf,b*ppf,.72) for c in (0,.4) for a,b in ((-6,0),(3,10))]
    jambs = [(c*ppf,0,.4*ppf,.72) for c in (0,3)]
    assert list(structural_gaps(face,jambs,ppf)) == [(0,3*ppf,0,.4*ppf)]
    assert not list(structural_gaps(face[:-1],jambs,ppf))
    assert not list(structural_gaps(face,jambs[:1],ppf))
    assert not list(structural_gaps(face+[(.2*ppf,0,3*ppf,.72)],jambs,ppf))


def test_reduced_plan_recovers_ground_portals_from_structural_gaps(tmp_path):
    import json
    from parse_plan_pdf import main
    path=Path(__file__).parent/'inputs'/'1802-raleigh-ave'/'city'/'permit_plans.pdf'
    if not path.exists():
        pytest.skip('private fixture unavailable')
    main(path, tmp_path)
    floor=json.loads((tmp_path/'house.json').read_text())['floors'][0]
    assert any(o['kind']=='opening' and 'structural-gap' in o['src'] for o in floor['openings'])


@pytest.mark.parametrize('missing', [None, 'leaf', 'cap', 'tag'])
def test_pocket_knockout_needs_caps_leaf_and_callout(missing):
    from parse_plan_pdf import pocket_portals
    with pymupdf.open() as doc:
        page=doc.new_page()
        page.draw_rect((40,80,55,85.25),color=None,fill=(.5,)*3)
        if missing!='cap':
            page.draw_rect((100,80,116,85.25),color=None,fill=(.5,)*3)
        page.draw_rect((55,84,100,85.25),color=None,fill=(1,)*3)
        if missing!='leaf':
            page.draw_polyline([(100,81.2),(142,81.2),(142,83.8),(100,83.8)])
        if missing!='tag':
            page.insert_text((64,96),'2480',fontsize=6)
        schedule=[dict(tag='2480',width=2+4/12,head=8,src='pdf:p1:door-callout')]
        matches=list(pocket_portals(page,18,schedule))
        if missing is None:
            assert [row[0] for row in matches] == [(0,55,100,80,85.25)]
        else:
            assert not matches


def test_hank_bath_four_pocket_opening_uses_painted_wall_caps(tmp_path):
    import json
    from parse_plan_pdf import main
    path=Path(__file__).resolve().parents[1]/'training/houses/4513-hank-ave/plans/Record Set.pdf'
    if not path.exists():
        pytest.skip('private fixture unavailable')
    main(path,tmp_path,datum_pages=[5,6,7])
    floor=json.loads((tmp_path/'house.json').read_text())['floors'][1]
    openings=[o for o in floor['openings'] if 'pocket-knockout' in o['src']]
    assert any(o['width']==pytest.approx(2.5,abs=.01) for o in openings)


def test_raleigh_native_dimensions_disagree_with_printed_scale():
    path=Path(__file__).parent/'inputs'/'1802-raleigh-ave'/'city'/'permit_plans.pdf'
    if not path.exists():
        pytest.skip('private fixture unavailable')
    with pymupdf.open(path) as doc:
        for page in (doc[7],doc[8]):
            assert measured_plan_scale(page,18)[0]==9
