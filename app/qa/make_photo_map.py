"""Build the local evidence map from the FPG schedule and curated photo assignments."""
import ast
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]

# Associations are review targets, not certified identifications. Blank sides
# mean no unambiguous corresponding view is currently indexed.
FPG_LINKS = [
 ('Entry hall','2 3 4 11 16 42','40'),
 ('Ground bedroom (candidate)','3 4 11 42','24'),
 ('Ground bedroom bath','4 42','7 39'),
 ('Ground bedroom suite (candidate)','','15'),
 ('Ground bedroom / adjoining circulation (unresolved)','',''),
 ('Living room / kitchen return (candidate)','37 41','20 30'),
 ('Living room / kitchen return (candidate)','37 41','20 30'),
 ('Kitchen','','10 21 26'),
 ('Living room','37 41','30'),
 ('Living room','37 41','5 13 20 27 28 30 35'),
 ('Living room','37 41','5 13 20 27 28 30 35'),
 ('Upper stair / primary-side hall (unresolved)','1 2 3 4 11 12 16 29 42',''),
 ('Upper circulation (candidate)','1 3 4 11 12 29 42',''),
 ('Upper hall / east bedroom (unresolved)','3 4 11 42',''),
 ('East bedroom or bath (unresolved)','4 42',''),
 ('East bedroom (candidate)','','18 19'),
 ('Upper bath (candidate)','','8'),
 ('Media lounge','','31 33'),
 ('Media lounge / west bath (unresolved)','',''),
 ('Primary-side room (unresolved)','41',''),
 ('Primary bedroom (candidate)','1 12 29 41','14'),
]


def ids(numbers):
    return [f'P{int(n):02d}' for n in numbers.split()]


def plan_data():
    return json.loads((ROOT/'app/plan-data.js').read_text().split('export default ',1)[1].strip().rstrip(';'))


def build():
    plan=plan_data(); floors=plan['floors']
    tree=ast.parse((ROOT/'app/derive_plan.py').read_text())
    handles=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                 and any(isinstance(k,ast.Name) and k.id=='facade_faces' for k in n.targets))
    openings=[(f+1,int(w),o) for f,floor in enumerate(floors) for w,group in floor['openings'].items() for o in group]
    openings += [(1, 7, dict(id=f'F1-W07-{start}', kind='window', facade='Courtyard return',
                             startIn=start, widthIn=18, sillIn=12, headIn=96)) for start in (12,67)]
    openings.sort(key=lambda entry: (entry[0],entry[1],entry[2]['startIn']))
    regular=[entry for entry in openings if entry[2].get('source')!='Permit plan']
    assert len(regular)==len(FPG_LINKS)
    permit_links={
        'F1-W00-3': ('Living room', '1 2 12 16 29', '5 20 27 30'),
        'F1-W04-0': ('Ground-floor fireplace / entry side (candidate)', '2 4 16 29 41 42', ''),
    }
    assert {o['id'] for _,_,o in openings if o.get('source')=='Permit plan'}==set(permit_links)
    links=dict(zip((o['id'] for _,_,o in regular),FPG_LINKS,strict=True)) | permit_links
    rows=[]
    for floor,wall,o in openings:
        room,ext,interior=links[o['id']]
        source=o.get('source','Photo only; inferred jambs'); conflict=None
        if not source.startswith('FPG LINE') and source!='Permit plan':
            conflict='Photo-supported candidate has no classified FPG opening span; verify raw plan jambs before certifying.'
        if o['id'] in {'F1-W11-0','F1-W11-45','F1-W11-117'}:
            conflict='Historic FPG span; R38 P37/P41 show one continuous courtyard assembly, not three openings.'
        if o['id']=='F2-W02-216':
            conflict='FPG station disagrees with R38 photo landmark estimate; editor uses merged photo placement.'
        rows.append(dict(opening_id=o['id'],kind=o['kind'],facade=o['facade'],floor=floor,room=room,
            plan_position=dict(wall_index=wall,wall_handles=handles[floor-1].split()[wall],source=source,
                               start_in=o['startIn'],width_in=o['widthIn'],sill_in=o['sillIn'],head_in=o['headIn'],
                               **({'citation': 'source/pages/plan_p10.png', 'note': o['vertical']} if source=='Permit plan' else {})),
            exterior_photos=ids(ext),interior_photos=ids(interior),conflict=conflict))
    # Keep an owner-reported, plan-unresolved opening distinct from the measured schedule.
    rows.append(dict(opening_id='U-SLIDER-LEFT',kind='window_candidate',facade='Live Oak end / Courtyard return',floor=1,
        room='Living room',plan_position=dict(wall_index=None,wall_handles='40:3F / 4B:4A',source='Owner #17; no independent jamb span classified',marker=[0,-16]),
        exterior_photos=ids('37 41'),interior_photos=ids('20 28 30 35'),conflict='Distinct window left of the slider not independently identified on the raw plan or separated from the adjoining glazing in the photos.'))
    def feature(id_,kind,facade,floor,room,wall,pos,ext,inside,source):
        return dict(opening_id=id_,kind=kind,facade=facade,floor=floor,room=room,plan_position=dict(wall_index=wall,
             wall_handles=handles[floor-1].split()[wall],source=source,marker=pos),
             exterior_photos=ids(ext),interior_photos=ids(inside),conflict=None)
    rows += [feature('FEAT-FIREPLACE','feature','Bouldin fireplace jog',1,'Living room',2,[7.5,1.9167],'1 2 16','5 20 27 30 35','FPG 7B/7C; Owner #11/#17'),
             feature('FEAT-STAIR-WINDOW','feature','Bouldin',2,'Stair / upper circulation (unresolved)',2,[19.5,1.17],'1 2 3 4 11 12 16 29 42','','Candidate FPG 7AA; not proven which sash serves stair'),
             feature('FEAT-CANTILEVER','feature','Bouldin / Live Oak / courtyard',2,'Upper living volumes',2,[25,1.17],'1 2 3 4 11 12 16 29 37 41 42','','FPG upper outline + permit pp. 12–13; projection does not show from inside'),
             feature('FEAT-CARPORT','feature','Carport end',1,'Open carport (no interior room)',5,[71,-6],'1 3 4 11 12 42','','Permit A100 / p12–13; FPG 18/17 anchors the adjoining house wall')]
    return rows, floors


def draw(rows,floors,path):
    width=2100; image=Image.new('RGB',(width,1170),'#f8f6ef'); d=ImageDraw.Draw(image)
    font=lambda size:ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',size)
    d.text((32,16),'LIVE OAK  /  EXTERIOR OPENINGS & PHOTO EVIDENCE',font=font(34),fill='#182925')
    d.text((34,63),'E: exterior photo IDs   ·   I: interior photo IDs   ·   Red: unconfirmed plan span   ·   Links are review candidates, not verified matches',font=font(20),fill='#4b5b54')
    placed=[]
    for i,f in enumerate(floors):
        yoff=122+512*i; sel=[(j+1,r) for j,r in enumerate(rows) if r['floor']==i+1]; outline=f['outline']
        xy=lambda p:(82+(p[0]+4)*11,yoff+(5-p[1])*11+55)
        d.text((32,yoff),['01 / GROUND FLOOR','02 / UPPER FLOOR'][i],font=font(24),fill='#182925')
        d.polygon([xy(p) for p in outline],fill='#e9e9dc'); d.line([xy(p) for p in outline+[outline[0]]],fill='#283d36',width=4)
        for wall in f['interior']: d.line([xy(p) for p in wall['ends']],fill='#84928a',width=3)
        for idx,(n,r) in enumerate(sel):
            pos=r['plan_position']; w=pos['wall_index']; color='#aa392d' if r['conflict'] else '#0d6b61'
            if 'marker' in pos: point=pos['marker']
            else:
                a,b=outline[w],outline[(w+1)%len(outline)]; length=((a[0]-b[0])**2+(a[1]-b[1])**2)**.5
                def at(inches):return [a[k]+(b[k]-a[k])*inches/(12*length) for k in (0,1)]
                d.line([xy(at(pos['start_in'])),xy(at(pos['start_in']+pos['width_in']))],fill=color,width=7)
                point=at(pos['start_in']+pos['width_in']/2)
            x,y=xy(point); bx=x; by=y+(-23 if point[1]>-7 else 24)
            # Separate nearby plan badges, keeping leaders on each opening station.
            while any(abs(bx-X)<29 and abs(by-Y)<24 for X,Y in placed): by+=28
            placed.append((bx,by))
            d.line((x,y,bx,by),fill=color,width=2);d.ellipse((bx-13,by-13,bx+13,by+13),fill=color)
            d.text((bx,by),str(n),anchor='mm',fill='white',font=font(15))
            row_x=1030; row_y=yoff+idx*27
            d.text((row_x,row_y),f'{n:02}  {r["opening_id"]}   {r["room"]}',font=font(16),fill=color)
            ext=','.join(r['exterior_photos']) or '—'; inside=','.join(r['interior_photos']) or '—'
            d.text((1455,row_y),f'E {ext}  /  I {inside}',font=font(14),fill='#233630')
    path.parent.mkdir(parents=True,exist_ok=True);image.save(path)


def main():
    rows,floors=build(); draw(rows,floors,ROOT/'build/crosscheck/photo_map.png')
    (ROOT/'pipeline/photo_map.json').write_text(json.dumps(rows,indent=2)+'\n')
    photos=json.loads((ROOT/'pipeline/photo_index.json').read_text())
    for p in photos:
        side=p['type']+'_photos';p['mapped_features']=[r['opening_id'] for r in rows if p['id'] in r[side]]
    (ROOT/'pipeline/photo_index.json').write_text(json.dumps(photos,indent=2)+'\n')
    openings=[r for r in rows if r['kind'] not in ('feature','window_candidate')]
    print(f'{len(openings)} scheduled openings, {sum(bool(r["exterior_photos"] and r["interior_photos"]) for r in openings)} with candidate links both sides, {sum(bool(r["conflict"]) for r in rows)} plan/photo conflicts or unclassified spans, {len(rows)-len(openings)-1} exterior features')


if __name__=='__main__':
    main()
