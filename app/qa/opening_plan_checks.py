"""Check mapped glass jambs against original FPG marks or the audited permit span."""
import json
from pathlib import Path
import math

ROOT = Path(__file__).resolve().parents[2]


def check(source, floors, width_audit=None):
    mapping = json.loads((ROOT/'pipeline/photo_map.json').read_text())
    stations={}
    for row in mapping:
        pos=row['plan_position']; key=row['opening_id']; floor=row['floor']-1
        if row['kind']=='feature': continue
        if pos['source'] == 'Permit plan':
            wall_key = f"{floor+1}:{pos['wall_index']+1}"
            audit = (width_audit or {}).get('walls', {}).get(wall_key, {})
            installed = [r for r in audit.get('installed', []) if r['id'] == key and r['source'] == 'Permit plan']
            stations[key] = (max(map(float, installed[0]['errorIn']))
                             if len(installed) == 1 and not audit['issues'] else 'unverified permit jamb span')
            continue
        if not pos['source'].startswith('FPG LINE '):
            stations[key]='no classified source mark'; continue
        mark=pos['source'].split()[-1]
        a,b=source.line(mark,floor)
        v=[b[i]-a[i] for i in (0,1)]; length=math.hypot(*v)
        if length<=0: stations[key]='degenerate source mark'; continue
        glass=[r for r in floors[floor] if r['kind']=='glazing' and r['openingId']==key]
        if len(glass)!=1: stations[key]='missing or duplicate glass'; continue
        projected=[((x-a[0])*v[0]+(z-a[1])*v[1])/length for x,_,z in glass[0]['pts']]
        error=round(12*max(abs(min(projected)),abs(max(projected)-length)),3)
        stations[key]=error
    return {'pass':bool(stations) and all(isinstance(e,float) and e<=3 for e in stations.values()), 'jambErrorInOrBlocker':stations}
