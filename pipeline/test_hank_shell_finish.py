"""Independent A3/A4 dimension controls for Hank's roof junction repair."""
from pathlib import Path
import json
import pymupdf
import pytest
from shapely.geometry import Point, Polygon
from roof_compile import compile_permit_roof, sheet_origin
from roof_record_sets import HANK_LAYOUT
from permit_roof import height, plane

CITY=Path(__file__).resolve().parents[1]/'build/scenes/4513-hank-ave/city'

@pytest.fixture(scope='module')
def compiled():
    pdf=CITY/'permit_plans.pdf'
    if not pdf.exists():
        pytest.skip('private city record set unavailable')
    house=json.loads((CITY/'house.json').read_text())
    with pymupdf.open(pdf) as doc:
        x,y=sheet_origin(doc,HANK_LAYOUT,house['floors'][0])
    return compile_permit_roof(pdf,house),lambda u,v:((u-x)/18,(y-v)/18)


def test_dormer_meets_a4_ridge_and_shed_top(compiled):
    roof,xy=compiled
    facets=[r for r in roof['facets'] if r['name'].startswith('east gable')]
    assert max(z for f in facets for _,_,z in f['vertices']) == pytest.approx((691.76-169.62)/18,abs=.01)
    dormers=[r for r in roof['facets'] if r['name'].startswith('Shed dormer')]
    assert len(dormers)==3
    for f in dormers:
        top=max(z for _,_,z in f['vertices'])
        assert top == pytest.approx((691.76-302.47)/18,abs=.03)
        assert min(z for _,_,z in f['vertices']) == pytest.approx((691.76-332.94)/18,abs=.01)


def test_a4_dormer_faces_retain_rough_openings(compiled):
    roof,xy=compiled
    y=xy(0,792.92)[1]
    for x in (1497.5,1605.5,1713.5):
        glazing=[r for r in roof['walls'] if r.get('material')=='glass' and
                 min(v[0] for v in r['vertices'])<xy(x,0)[0]<max(v[0] for v in r['vertices'])]
        assert len(glazing)==1
        g=glazing[0]['vertices']
        assert min(v[2] for v in g)==pytest.approx((691.76-409.39)/18,abs=.01)
        assert max(v[2] for v in g)==pytest.approx((691.76-346.01)/18,abs=.01)
        assert all(abs(v[1]-y)<.17 for v in g)


def test_dormer_cheeks_close_both_face_corners(compiled):
    roof,xy=compiled
    face_y=xy(0,792.92)[1]
    lower=(691.76-420.74)/18
    for i in range(1,4):
        cheeks=[w for w in roof['walls'] if w['name']==f'Dormer cheek {i}']
        assert len(cheeks)==2
        for w in cheeks:
            at_face=[z for _,y,z in w['vertices'] if abs(y-face_y)<.002]
            assert len(at_face)==2, f'cheek {i} misses the A6 face plane'
            assert min(at_face)==pytest.approx(lower,abs=.002)
            assert max(at_face)==pytest.approx((691.76-332.94)/18+9/54,abs=.002)


def test_end_gable_attic_faces_cover_city_wall_stations(compiled):
    roof,xy=compiled
    for u,v in [(435.87,906.17),(1779.87,1008.17)]:
        point=Point(xy(u,v))
        from shapely.geometry import LineString
        infill=[r for r in roof['walls'] if r['name']=='Upper wall to roof' and
                LineString([p[:2] for p in r['vertices'][:2]]).distance(point)<.005 and
                max(p[2] for p in r['vertices'])>27]
        assert infill, f'open attic at PDF station {(u,v)}'


def test_master_roof_has_a1_wall_and_a4_gable_infill(compiled):
    roof,xy=compiled
    from shapely.geometry import LineString
    for u,v in [(853.25,560),(965,390.92),(1105,390.92),(1213.25,500)]:
        point=Point(xy(u,v))
        rows=[r for r in roof['walls'] if 'A1 exterior run' in r['src'] and
              LineString([p[:2] for p in r['vertices'][:2]]).distance(point)<.006]
        assert rows, f'open master roof above exterior run {(u,v)}'
        assert min(p[2] for r in rows for p in r['vertices'])<10.10


def test_a4_lower_awning_underside_and_brace(compiled):
    roof,xy=compiled
    rear=next(f for f in roof['facets'] if f['name']=='Rear lower canopy 1')
    assert min(v[2] for v in rear['vertices']) == pytest.approx((1364.42-1206.35)/18,abs=.01)
    assert rear['thickness']==pytest.approx((1214.91-1206.35)/18,abs=.01)
    for name in ('Rear lower canopy 1','Rear lower canopy 2','Front lower canopy'):
        members=[s for s in roof.get('members',[]) if s['name']==name+' knee brace']
        assert len(members)==2
        assert all(min(y for x,y,z in m['vertices'])==max(y for x,y,z in m['vertices']) and m['width']>0 for m in members)
        assert all(max(z for x,y,z in m['vertices'])-min(z for x,y,z in m['vertices'])>2 for m in members)


def test_rear_upper_awning_has_two_attached_elevation_braces(compiled):
    roof, xy = compiled
    awning = next(f for f in roof['facets'] if f['name']=='Rear upper awning')
    eq = plane(awning['vertices'])
    braces = [m for m in roof['members'] if m['name']=='Rear upper awning knee brace']
    assert len(braces)==2
    for m in braces:
        a,b,c,d=m['vertices']
        assert a[0]==pytest.approx(xy(433.25,0)[0],abs=.01)
        assert c[2]==pytest.approx(height(eq,c[:2])-awning['thickness'],abs=.001)
        assert d[2]>a[2]


def test_balcony_assembly_connects_a1_posts_to_a4_wrapped_beams(compiled):
    roof, xy = compiled
    from shapely.geometry import LineString
    beams = [m for m in roof['members'] if m['name']=='Balcony wrapped beam']
    posts = [m for m in roof['members'] if m['name']=='Balcony post']
    assert len(beams)==len(posts)==2
    for m, y in zip(posts, (737.42,407.42)):
        a,b,c,d=m['vertices']
        assert (a[0]+b[0])/2==pytest.approx(xy(641.75,y)[0],abs=.001)
        assert a[1]==pytest.approx(xy(641.75,y)[1],abs=.001)
        assert m['width']==pytest.approx(.5)
        assert a[2]<.01
        host=[b for b in beams if LineString([v[:2] for v in b['vertices'][:2]]).distance(Point(xy(641.75,y)))<b['width']/2-.01]
        assert len(host)==1
        assert c[2]==pytest.approx(host[0]['vertices'][0][2])
        assert host[0]['vertices'][-1][2]==pytest.approx(11.688-.4)


def test_generated_attic_wall_tops_do_not_coincide_with_roof_skin(compiled):
    roof, _ = compiled
    from shapely.geometry import LineString
    skins=[(Polygon([v[:2] for v in f['vertices']]),plane(f['vertices'])) for f in roof['facets'] if f['name']=='east gable south']
    checked=0
    for wall in roof['walls']:
        if wall['name']!='Upper wall to roof':
            continue
        a,b=wall['vertices'][3],wall['vertices'][2]
        for shape,eq in skins:
            if not shape.buffer(.0001).covers(LineString([a[:2],b[:2]])):
                continue
            if max(abs(v[2]-height(eq,v[:2])) for v in (a,b))>.05:
                continue
            assert max(v[2]-height(eq,v[:2]) for v in (a,b))<-.001
            checked+=1
    assert checked


def test_garage_wall_closes_to_the_lower_east_eave(compiled):
    from shapely.geometry import LineString, Point
    roof, xy = compiled
    for u in (1420, 1500, 1650, 1775):
        p = Point(xy(u,1223.42))
        assert any(w['name']=='Garage wall to eave' and
                   LineString([v[:2] for v in w['vertices'][:2]]).distance(p)<.001 and
                   w['vertices'][0][2] == pytest.approx(10.092,abs=.001) and
                   w['vertices'][2][2] == pytest.approx(17.04,abs=.03) for w in roof['walls']), u


def test_recessed_facade_keeps_plate_to_floor_infill(compiled):
    from shapely.geometry import LineString, Point
    roof, xy = compiled
    rim, = [w for w in roof['walls'] if w['name']=='Recessed wall at floor rim']
    edge = LineString([p[:2] for p in rim['vertices'][:2]])
    assert all(edge.distance(Point(xy(u,1151.42)))<.001 for u in (860,1080,1225,1405))
    assert [p[2] for p in rim['vertices']] == pytest.approx([10.092,10.092,11.688,11.688],abs=.001)
    assert any(w['name']=='Garage return to eave' for w in roof['walls'])


def test_east_gable_fascia_runs_continuously_under_its_exposed_eave(compiled):
    roof, xy = compiled
    fascia, = [w for w in roof['walls'] if w['name']=='East gable eave fascia']
    a,b,c,d=fascia['vertices']
    for actual, expected in zip(sorted([a[:2],b[:2]]),sorted([xy(1399.25,1235.42),xy(1791.50,1235.42)])):
        assert actual==pytest.approx(expected,abs=.001)
    edge=plane(next(f['vertices'] for f in roof['facets'] if f['name']=='east gable south'))
    assert c[2]==pytest.approx(height(edge,c[:2]),abs=.001)
    assert d[2]==pytest.approx(height(edge,d[:2]),abs=.001)
    assert d[2]-a[2]==pytest.approx(10.08/18,abs=.001)


def test_side_bay_has_header_to_eave_above_a4_window_heads(compiled):
    roof,xy=compiled
    from shapely.geometry import LineString
    for u in (1230,1309,1390):
        p=Point(xy(u,1151.42))
        rows=[w for w in roof['walls'] if w['name']=='Side bay header' and
              LineString([v[:2] for v in w['vertices'][:2]]).distance(p)<.002]
        assert len(rows)==1, f'open side bay above A2 station {u}'
        bottom,_,top,_=[v[2] for v in rows[0]['vertices']]
        assert bottom==pytest.approx(11.688+(1186.90-1042.52)/18,abs=.002)
        assert top==pytest.approx(11.688+(1186.90-958.38+18-10.08)/18,abs=.002)


def test_roof_is_present_at_documented_8_in_12_gable_strip(compiled):
    roof,xy=compiled
    q=Point(xy(1025,370))
    f=[f for f in roof['facets'] if Polygon([v[:2] for v in f['vertices']]).covers(q)]
    assert len(f)==1
    assert f[0]['pitch']==pytest.approx(8/12)
