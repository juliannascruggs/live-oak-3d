"""Regenerate plan-data.js: uv run --with ezdxf python app/derive_plan.py."""
import json
from pathlib import Path
import ezdxf

app = Path(__file__).resolve().parent
m = ezdxf.readfile(next((app.parent / 'source').glob('*.dxf'))).modelspace()
checks = [('5B9',717), ('5CB',273), ('5EF',186), ('BDA',749), ('BE3',229), ('C7C',198), ('C34',460), ('C3D',92)]
scale = 717 / m.doc.entitydb['5B9'].dxf.start.distance(m.doc.entitydb['5B9'].dxf.end) / 12
y0 = m.doc.entitydb['2'].dxf.start.y

def pt(x,y,floor):
    if floor: x,y = x-779,y-176.62265935644336
    return [round((x-113)*scale,8),round((y0-y)*scale,8)]

def line(handle,floor):
    l=m.doc.entitydb[handle].dxf
    return [pt(v.x,v.y,floor) for v in (l.start,l.end)]

# Exterior traced along outer faces, including the stepped entry and rear bay.
ground = [(113,y0+2),(154,y0+2),(154,y0-23),(252,y0-23),(252,y0),(830,y0),(830,y0+186),(477,y0+186),(477,y0+275),(106,y0+275),(106,y0+196),(113,y0+196)]
upper = [(902,-302),(1152,-302),(1152,-271),(1651,-271),(1651,-73),(1454,-73),(1454,-49),(1362,-49),(1362,-73),(902,-73)]
# Wall source handles / thickness (inches) / optional openings [fraction, width in].
parts = [
 [('4',5,[[.77,34]]),('11',7,[[.33,32],[.70,30]]),('4C',5,[[.58,32]]),('50',5,[[.23,32]]),('97',5,[]),('A3',5,[[.56,28]]),('BA',7,[[.38,33]]),('D0',5,[]),('40C',5,[]),('41B',5,[]),('47F',5,[]),('480',5,[]),('481',5,[[.68,32]]),('485',5,[]),('569',5,[])],
 [('650',5,[[.33,31]]),('655',5,[[.74,32]]),('658',5,[[.34,32]]),('677',7,[[.72,34],[.23,30]]),('679',5,[[.48,30]]),('6AB',5,[]),('6BB',5,[[.31,30]]),('69E',5,[]),('9E5',5,[]),('700',5,[[.48,32]]),('70B',5,[[.23,31]]),('712',5,[[.8,30]]),('74C',5,[[.51,30]]),('77A',5,[[.6,30]]),('764',6,[[.59,32]]),('7D7',5,[[.63,28]]),('7E4',7,[[.58,30]])]]
# Each handle spans an opening in FPG; full-length perimeter lines are reference traces,
# not opaque fills. A pair of handles () can be replaced by explicit photo-inferred jambs.
# Heights are inches above local finished floor, estimated from p12/p13 and photos.
# wall, facade, symbol line OR photo offset pair, type, sill, head, photo note
schedule = [
 [(4,'Bouldin','28C','entry',0,96,'001_img4 / 002_img6'),
  (4,'Bouldin','26F','stacked',18,100,'001_img4 / 002_img6'),
  (5,'Carport end','253','frosted',15,93,'002_img6'),
  (6,'Interior lot side','274','slider',0,96,'020_img22 / 022_img23, primary'),
  (6,'Interior lot side','296','slider',0,96,'listing courtyard/hall glazing; operation inferred'),
  (7,'Courtyard return',(12,30),'window',12,96,'016_img16, inferred jambs'),
  (7,'Courtyard return',(67,85),'window',12,96,'016_img16, inferred jambs'),
  (8,'Courtyard long wall','402','backsplash',38,53,'011_img15'),
  (11,'Live Oak end','446','window',12,96,'004_img1 / 038_img39'),
  (11,'Live Oak end','473','slider',0,96,'004_img1 / 038_img39'),
  (11,'Live Oak end','467','slider',0,96,'004_img1 / 038_img39')],
 [(2,'Bouldin','7AA','window',20,102,'001_img4 / 002_img6'),
  (2,'Bouldin','A25','window',20,102,'001_img4 / 002_img6'),
  (2,'Bouldin','9D9','window',20,102,'001_img4 / 002_img6'),
  (3,'Carport end','A74','window',23,101,'002_img6'),
  (4,'Interior lot side','A43','window',22,101,'p12/p13 elevation proportions'),
  (4,'Interior lot side','A3E','frosted',25,101,'034_img35, room correspondence inferred'),
  (6,'Interior lot side','A17','ribbon',67,102,'024_img26 / 025_img27'),
  (8,'Interior lot side','9E2','window',22,101,'p12/p13 elevation proportions'),
  (8,'Interior lot side','78D','window',22,101,'p12/p13 elevation proportions'),
  (9,'Live Oak end','788','window',32,102,'004_img1')]]

def openings(floor, outline):
    result = {}
    for wall, facade, source, kind, sill, head, photo in schedule[floor]:
        a,b = outline[wall], outline[(wall+1)%len(outline)]
        length = sum((v-u)**2 for u,v in zip(a,b))**.5
        if isinstance(source,str):
            def along(p):
                return round(sum((v-u)*(w-u) for u,v,w in zip(a,b,p))/length*12,4)
            start,end = sorted(map(along,line(source,floor)))
        else:
            start,end = source
        assert -.001 <= start < end <= length*12+.001, (floor,wall,source,start,end,length)
        row = dict(id=f'F{floor+1}-W{wall:02d}-{start:g}', facade=facade, startIn=start,
                   widthIn=round(end-start,4), sillIn=sill, headIn=head, kind=kind,
                   source=f'FPG LINE {source}' if isinstance(source,str) else 'Photo only; inferred jambs', vertical=photo)
        result.setdefault(wall,[]).append(row)
    for rows in result.values():
        rows.sort(key=lambda r:r['startIn'])
        assert all(a['startIn']+a['widthIn']<=b['startIn'] for a,b in zip(rows,rows[1:]))
    return result
data = {'feetPerUnit':scale,'floors':[], 'checks':[]}
for handle,inch in checks:
    e=m.doc.entitydb[handle].dxf
    data['checks'].append([handle,inch,round(e.start.distance(e.end)*scale*12,8)])
for i,p in enumerate([ground,upper]):
    outline = [pt(*v,i) for v in p]
    data['floors'].append({'outline':outline,'interior':[{'handle':h,'ends':line(h,i),'thickness':t/12,'openings':o} for h,t,o in parts[i]],'openings':openings(i,outline)})
data['frontSpan'] = [pt(113,y0,0),pt(830,y0,0)]
(app/'plan-data.js').write_text('/* Generated by derive_plan.py. Model coordinates in feet. */\nexport default '+json.dumps(data,indent=2)+';\n')
print('Scale checks (handle, annotation inches, geometry inches):', data['checks'])
