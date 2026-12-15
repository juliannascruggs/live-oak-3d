import pymupdf as pdf
from roof_compile import compile_permit_roof


def permit(tmp_path, *, ridge=15, missing_face=False, roof_opening=None, detail_scale=False):
    doc = pdf.open()
    floor = doc.new_page(width=650, height=620)
    for x,y,w,h in [(80,100,360,180),(90,120,340,140)]:
        floor.draw_rect(pdf.Rect(x,y,x+w,y+h))
    for x,y,label in [(140,170,'KITCHEN'),(230,225,'LIVING'),(340,190,'BEDROOM')]:
        floor.insert_text((x,y),label)
    labels = [{'text':t, 'at':[(r.x0+r.x1-160)/36,(200-r.y0-r.y1)/36]}
              for t in ('KITCHEN','LIVING','BEDROOM') for r in floor.search_for(t)]
    plan = doc.new_page(width=650, height=620)
    plan.insert_text((80,475),'ROOF PLAN')
    plan.insert_text((80,495),'1/4\" = 1\'-0\"')
    for a,b in ([(145,253)] if missing_face else [(145,253),(253,361)]):
        shape=plan.new_shape()
        shape.draw_rect(pdf.Rect(130,a,526,b))
        if a==145 and roof_opening:
            shape.draw_rect(pdf.Rect(236,195,296,221))
        shape.finish(color=(0,0,0),fill=(1,1,1),even_odd=True)
        shape.commit()
    if roof_opening and roof_opening!='unlabeled':
        plan.insert_text((240,212),roof_opening,fontsize=8)
    for x,y,w,h in [(148,163,360,180),(158,183,340,140)]:
        plan.draw_rect(pdf.Rect(x,y,x+w,y+h))
    for y,d in [(197,-1),(302,1)]:
        plan.insert_text((320,y),'10:12')
        tip,base=pdf.Point(369,y+d*17),pdf.Point(369,y+d*8)
        plan.draw_polyline([tip,base+(-2,0),base+(2,0),tip],fill=(0,0,0))
        plan.draw_line(tip,pdf.Point(369,y-d*22))
    side = doc.new_page(width=650, height=620)
    side.insert_text((80,475),'SIDE ELEVATION')
    side.insert_text((80,495),'1/4\" = 1\'-0\"')
    if detail_scale:
        side.insert_text((400,495),'1/2\" = 1\'-0\"')
    for h,t in [(0,'LEVEL 1'),(9,'T.O.P. 1'),(10,'EAVE'),(ridge,'ROOF RIDGE')]:
        y=440-18*h
        side.insert_text((20,y-12),t)
        side.insert_text((20,y-2),f"{h}' - 0\"")
        side.draw_line((17,y),(110,y))
    p=tmp_path/'unseen-permit.pdf'; doc.save(p)
    points=[(0,0),(20,0),(20,-10),(0,-10)]
    walls=[dict(a=a,b=b,id=f'w{i}',exterior=True,t=.3,src='pdf:p1:wall face')
           for i,(a,b) in enumerate(zip(points,points[1:]+points[:1]))]
    h=dict(scale_log=[dict(page=1,level=0,ok=True,scale_ppf=18,scale_src='printed')],
           floors=[dict(level=0,z=0,ceiling=9,outline=points,outline_src='pdf:p1:floor',
                        walls=walls,rooms=[dict(poly=[(.5,-.5),(19.5,-.5),(19.5,-9.5),(.5,-9.5)])],labels=labels)])
    return p,h


def test_unknown_roof_pdf_builds_pitch_and_gable_walls(tmp_path):
    out=compile_permit_roof(*permit(tmp_path))
    assert out and not out['errors']
    assert len(out['facets']) == 2
    assert len(out['walls']) >= 6
    assert max(v[2] for f in out['facets'] for v in f['vertices']) == 15
    assert all('pdf:p2' in row['src'] and 'pdf:p3' in row['src'] for row in out['facets']+out['walls'])


def test_labeled_skylight_is_glazed_in_its_host_plane(tmp_path):
    out=compile_permit_roof(*permit(tmp_path,roof_opening='SKYLIGHT'))
    assert not out['errors']
    glass, = [f for f in out['facets'] if f.get('material')=='glass']
    assert 'SKYLIGHT' in glass['src'] and glass['pitch']==5/6
    assert {p[2] for p in glass['vertices']} == {12.3148148, 13.5185185}


def test_unlabeled_opening_is_not_filled(tmp_path):
    out=compile_permit_roof(*permit(tmp_path,roof_opening='unlabeled'))
    assert out['audit']['candidate_faces']==2 and not out['facets']
    assert out['audit']['uncovered_room_sqft'][0]>4


def test_dimension_chain_disambiguates_scale_on_elevation_sheet(tmp_path):
    out=compile_permit_roof(*permit(tmp_path,detail_scale=True))
    assert not out['errors'] and out['audit']['elevation_pages']==[3]


def test_concave_roof_closes_both_crossings_of_exterior_wall():
    from roof_compile import roof_closures

    rim=[(0,0),(10,0),(10,7),(7,7),(7,2),(3,2),(3,7),(0,7)]
    face=dict(vertices=[(x,y,10+x/5) for x,y in rim],src='roof plan and elevation')
    floor=dict(z=0,ceiling=9,walls=[dict(exterior=True,a=(0,5),b=(10,5),src='exterior wall')])
    walls,_=roof_closures([face],[0],[floor],split_wall_runs=True)
    assert len(walls)==2
    assert sorted(sorted(p[0] for p in w['vertices'][:2]) for w in walls)==[[0,3],[7,10]]
    assert all(p[2]==10+p[0]/5 for w in walls for p in w['vertices'][2:])


def test_wrong_elevation_cannot_install_roof(tmp_path):
    out=compile_permit_roof(*permit(tmp_path,ridge=16))
    assert out and 'eave/ridge pair' in out['errors'][0] and not out['facets']


def test_missing_roof_face_leaves_occupied_area_uncovered(tmp_path):
    out=compile_permit_roof(*permit(tmp_path,missing_face=True))
    assert out['audit']['candidate_faces']==1 and out['errors']
    assert not out['facets'] and not out['walls']


def test_compiled_roof_and_wall_tops_block_editor_sightlines(tmp_path):
    import json
    from pathlib import Path
    import shutil
    import subprocess
    import pytest

    root=Path(__file__).resolve().parents[1]
    if not shutil.which('node') or not (root/'build/node_modules/three').is_dir():
        pytest.skip('editor mesh QA requires Node and Three.js')
    path, house=permit(tmp_path,roof_opening='SKYLIGHT')
    roof=compile_permit_roof(path,house)
    assert not roof['errors']
    house.update(roof_facets=roof['facets'],roof_walls=roof['walls'])
    (tmp_path/'house.json').write_text(json.dumps(house))
    probe=subprocess.run(['node','--input-type=module','-e', '''
      import assert from 'node:assert/strict';
      import {readFileSync} from 'node:fs';
      import * as T from './build/node_modules/three/build/three.module.js';
      import {buildHouse} from './app/data/build.js';
      const house=JSON.parse(readFileSync(process.argv[1]));
      function shots(data){
        const root=buildHouse(T,{house:data}); root.updateMatrixWorld(true);
        const roof=root.getObjectByName('roof');
        const skylight=roof.getObjectByName('Permit skylight');
        if(skylight) assert.equal(skylight.material.transparent,true);
        const shoot=(start,dir,end,kind)=>new T.Raycaster(new T.Vector3(...start),new T.Vector3(...dir),0,end)
          .intersectObject(roof,true).some(hit=>hit.object.userData.kind===kind);
        return [shoot([10,22,3.5],[0,-1,0],10,'roof'),shoot([-4,13,5],[1,0,0],4.25,'roof-wall')];
      }
      assert.deepEqual(shots(house),[true,true]);
      assert.deepEqual(shots({...house,roof_walls:[]}),[true,false]);
      assert.deepEqual(shots({...house,roof_facets:house.roof_facets.filter(f=>f.vertices.every(p=>p[1]<=-5.999))}),[false,true]);
    ''',str(tmp_path/'house.json')],cwd=root,capture_output=True,text=True)
    assert probe.returncode==0,probe.stderr
