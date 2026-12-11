"""Check ordered structural openings on the cold default editor against photo facts."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]

SCENE = """() => {
 const root=qaScene.children.find(o=>o.userData.sourceUnits==='feet'), walls={};
 root.updateMatrixWorld(true);
 for(const [i,name] of ['Ground floor','Upper floor'].entries()){
  const floor=root.getObjectByName(name);
  for(const wall of floor.children.filter(o=>/^Facade \\d+$/.test(o.name))){
   const key=`${i+1}:${wall.name.split(' ')[1]}`;
   walls[key]=[];
   wall.traverseVisible(o=>{
    if(!o.isMesh || (o.name!=='Glazing' && !o.parent.userData.openingId))return;
    if(o.name!=='Glazing' && o.parent.getObjectByName('Glazing'))return;
    const p=o.parent, data=p.userData;
    const x=wall.worldToLocal(o.getWorldPosition(o.position.clone())).x;
    const width=o.geometry.parameters?.width||0;
    const kind=data.openingKind||(/^(entry|slider|door) ·/.test(p.name)?'door':'window');
    walls[key].push({id:data.openingId??o.name, fact:data.factId??null, kind,x,width});
   });
  }
 }
 return walls;
}"""


def compare(expected, actual):
    report = {}
    for key in sorted(expected.keys() | actual.keys(), key=lambda k: tuple(map(int,k.split(':')))):
        wall = expected.get(key)
        if wall is None or key not in actual:
            report[key] = {'status':'FAIL','issues':['wall missing in photo register or scene']}
            continue
        found = sorted(actual[key], key=lambda o:o['x'])
        wanted = wall['openings']
        length = wall['length']
        issues, unverified, seen = [], [], []
        for o in found:
            a,b = [(o['x']+sign*o['width']/2)/length for sign in (-1,1)]
            matches = [f for f in wanted if max(a,f['span'][0]) < min(b,f['span'][1])]
            if o['fact']:
                # R40: the separate DXF audit checks the position. Photo
                # fractions help identify a sash; they are not its tolerance.
                matches = [f for f in wanted if f['id']==o['fact']]
            if len(matches)==1 and matches[0]['kind']==o['kind']:
                seen.append(matches[0]['id'])
                continue
            if o['fact'] or matches or wall['complete'] or any(a<hi and lo<b for lo,hi in wall['clear']):
                issues.append(f"extra, shifted or wrong type: {o['id']}")
            else:
                unverified.append(o['id'])
        if seen != [o['id'] for o in wanted]:
            issues.append(f'count/order: photo {len(wanted)} {[o["id"] for o in wanted]}; matched model {len(seen)} {seen}')
        status = ('FAIL' if issues else 'PLAN_ONLY' if not wall['photos']
                  else 'PASS' if wall['complete'] else 'PARTIAL')
        report[key] = {'status':status,
                       'label':wall['label'],'photo': [o['kind'] for o in wanted],
                       'matched':len(seen), 'model':[o['kind'] for o in found],
                       'issues':issues, 'unverified':unverified,
                       'photos':wall['photos']}
    return report


def check(page):
    sys.path.insert(0,str(ROOT/'pipeline'))
    from photo_facts import exterior_index, load_plan, merge, read_json, wall_map
    inv = read_json(ROOT/'pipeline/opening_inventory.json')
    model = load_plan(ROOT/'app/opening-data.js')
    labels = read_json(ROOT/'pipeline/liveoak_wall_labels.json')['walls']
    plan = load_plan(ROOT/'app/plan-data.js')
    fresh = merge(read_json(ROOT/'pipeline/opening_photo_facts.json'), wall_map(plan, labels),
                  exterior_index(ROOT/'pipeline/photo_index.json'))
    if fresh != inv:
        raise ValueError('Stale merged photo inventory: rerun pipeline/photo_facts.py')
    if set(model)!=set(inv['walls']) or any(
        model[key] != {**{field:wall[field] for field in ('label','length','complete','clear')},
                       'openings':[{field:o[field] for field in ('id','identity','kind','photos','span','height')}
                                   for o in wall['openings']]}
        for key,wall in inv['walls'].items()):
        raise ValueError('Editor photo data differs from reviewed inventory: regenerate the JS module')
    return compare(inv['walls'], page.evaluate(SCENE))
