"""Compare visual and geometry lanes on the unchanged replay labels."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from datetime import datetime, timezone

from geometry_judge import reconcile, score

HERE = Path(__file__).resolve().parent
ELEMENTS = {'parapet':'roof parapet','slab-edge':'upper slab edge','foundation':'foundation',
            'landing':'stair landing','fence':'chain-link fence','approach':'entry approach','desk':'desk'}
# Require evidence of the symptom, not just a nearby object or a category enum.
RULES = {
 'roof parapet':(r'parapet|roof.{0,30}(?:edge|fascia|lip)|white.{0,15}(?:fascia|lip)',r'projec|overhang|jut|lip|outward'),
 'upper slab edge':(r'(?:slab|floor|stor[ey]+|level).{0,20}(?:edge|band|rim|finish)',r'tan|wood|floor finish|brown'),
 'foundation':(r'base|foundation|plinth|house.*ground',r'gap|float|lift|suspend|visible beneath|ground below'),
 'stair landing':(r'stair|intermediate landing',r'projec|jut|penetrat|extends past|through'),
 'chain-link fence':(r'chain.link|wire.mesh|wire fence|mesh fence',r'unsupported|invented|unwarranted|no source|not (?:in|on) the (?:plan|photo)|does not belong'),
 'entry approach':(r'entry|walkway|approach|path|landing',r'buried|disconnect|gap|miss|interrupt|clipp|terminat'),
 'desk':(r'desk|cabinet|rectangular block|built.in',r'projec|protrud|penetrat|through|jut'),
 'front fence':(r'fence|slat',r'buried|penetrat|below|beneath|through|intersect'),
 'hood ceiling':(r'hood|cooktop|range|kitchen',r'gap|daylight|sky|stop short|separat'),
 'stair wall head':(r'stair|landing',r'visible through|see.through|gap|exposed behind'),
}


def classify(claim, *, strict=False):
    text = (claim.get('element','')+' '+claim['detail']).lower()
    matched=[name for name,patterns in RULES.items() if all(re.search(p,text) for p in patterns)]
    # A neighboring planter edge is not the paved door route. Fence panels
    # touching gravel (or missing a plinth) do not establish burial in grade.
    if strict:
        element = claim.get('element','').lower()
        if 'entry approach' in matched and not re.search(r'\b(approach|walkway|walk|path|paving|entry landing)\b',element):
            matched.remove('entry approach')
        if 'front fence' in matched and not re.search(r'bur(?:y|ied|ial)|penetrat|intersect|(?:below|beneath|through|clips? into) (?:the )?(?:grade|terrain|ground|gravel|soil)',text):
            matched.remove('front fence')
    # Distinct overlapping descriptions should stay unresolved, never pick the keyed class.
    return dict(claim, element=matched[0] if len(matched)==1 else 'unclassified')


def load(path):
    return json.loads(path.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('replay',type=Path)
    p.add_argument('receipts',type=Path,nargs='+')
    p.add_argument('--coverage',type=Path, required=True)
    p.add_argument('--geometry-overrides',type=Path)
    p.add_argument('--ledger',type=Path,required=True)
    p.add_argument('--key',type=Path,default=HERE/'answer_key.json',help='Use the exact original key for archived split comparisons')
    a=p.parse_args()
    key=a.key.read_bytes()
    key_sha=hashlib.sha256(key).hexdigest()
    labels=json.loads(key)['cases']
    regions=load(a.coverage)
    for folder in a.receipts:
        prior=load(folder/'score.json')
        split=prior['split']
        truth={}; raw={}; visual={}; geometry={}; combined={}; diagnostics={}; proven=clean=0
        selected = [label for label in labels if label['split']==split and not label.get('unscored')
                    and f"{label['id']}-bad" in prior['per_state']]
        expected = {f"{label['id']}-{state}" for label in selected for state in ('bad','control')}
        if not expected or expected != set(prior['per_state']):
            raise ValueError(f'{folder.name}: key and receipt states disagree')
        for label in selected:
            case=label['id']
            for state in ('bad','control'):
                ident=f'{case}-{state}'
                r=load(folder/ident/'result.json')
                original=a.replay/ident
                override=a.geometry_overrides/ident/'geometry.json' if a.geometry_overrides else None
                if override and override.is_file():
                    if (override.parent/'source.txt').read_text() != (original/'source.txt').read_text():
                        raise ValueError(f'{folder.name}: geometry source mismatch {ident}')
                evidence=load(override if override and override.is_file() else original/'geometry.json')
                for view,h in r['images'].items():
                    paths=[original/f'{view}.png',folder.parent/'replay'/ident/f'{view}.png']
                    if not any(f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==h for f in paths):
                        raise ValueError(f'{folder.name}: image mismatch {ident}/{view}')
                for record in evidence:
                    record['coverage']=regions.get(record['element'],{})
                element=label.get('element') or ELEMENTS[case]
                target={'element':element,'coverage':regions[element]}
                test=next((g for g in evidence if g['element']==target['element']),{})
                proven += state=='bad' and test.get('status')=='fail'
                clean += state=='control' and test.get('status')=='pass'
                truth[ident]=target if state=='bad' else None
                raw[ident]=list(map(classify,r['findings']))
                visual[ident]=list(map(classify,r['surviving']))
                decisions=reconcile(raw[ident],evidence)
                combined[ident]=decisions['confirmed']
                geometry[ident]=[dict(element=g['element'],view=v,location=[(b[0]+b[2])/2,(b[1]+b[3])/2])
                                for g in evidence if g['status']=='fail' and (cv:=g.get('coverage'))
                                for v,b in [next(iter(cv.items()))]]
                diagnostics[ident]={'target_probe':test.get('status','unscored'),'arbitration':decisions}
        result=dict(timestamp=datetime.now(timezone.utc).isoformat(),folder=folder.name,split=split,
                    method='element+location v1 (retrospective)',answer_key_sha256=key_sha,
                    original_answer_key_sha256=prior['answer_key_sha256'],
                    regions_sha256=hashlib.sha256(a.coverage.read_bytes()).hexdigest(),
                    scores={name:score(truth,values) for name,values in [('raw',raw),('visual',visual),('geometry',geometry),('arbiter',combined)]},
                    target_probe_bad=proven,target_probe_controls=clean,diagnostics=diagnostics)
        (folder/'rescore.json').write_text(json.dumps(result,indent=2)+'\n')
        with a.ledger.open('a') as f: f.write(json.dumps({k:v for k,v in result.items() if k!='diagnostics'})+'\n')
        print(folder.name,result['scores'],f'probe pairs: {proven} bad / {clean} clean')

if __name__=='__main__': main()
