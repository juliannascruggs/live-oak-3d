"""Score a complete equal-view A/B by frozen object, symptom and location."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from geometry_judge import reconcile, score
from finder import write
from rescore import classify, ELEMENTS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('replay','with_photo','without_photo','output'):
        p.add_argument(name,type=Path)
    p.add_argument('--geometry-overrides',type=Path)
    p.add_argument('--split',choices=('tune','holdout'),default='holdout')
    a = p.parse_args()
    key = HERE/'answer_key.json'
    regions = HERE/'regions.json'
    rubric = read(regions)
    labels = [r for r in read(key)['cases'] if r['split']==a.split and not r.get('unscored')]
    mapping = read(HERE/'liveoak-photo-replay.json')
    photos = {x['id']:x for x in read(ROOT/'pipeline/photo_index.json')}
    targets, results = {}, {lane:{} for lane in ('geometry','photo_visual','photo_combined','blind_visual','blind_combined')}
    for row in labels:
        element = row.get('element') or ELEMENTS[row['id']]
        for state in ('bad','control'):
            sid = f"{row['id']}-{state}"
            original = a.replay/sid
            revision = row.get('bad',row.get('fixed','')+'^') if state=='bad' or row.get('control') else row['fixed']
            expected = subprocess.check_output(['git','rev-parse',revision],cwd=ROOT,text=True).strip()
            if (original/'source.txt').read_text().split()[0] != expected:
                raise ValueError(f'{sid}: wrong replay source')
            targets[sid] = dict(element=element, coverage=rubric[element]) if state=='bad' else None
            geometry = original/'geometry.json'
            if a.geometry_overrides and (override:=a.geometry_overrides/sid/'geometry.json').is_file():
                if (override.parent/'source.txt').read_bytes() != (original/'source.txt').read_bytes():
                    raise ValueError(f'{sid}: wrong geometry source')
                geometry = override
            evidence = read(geometry)
            for r in evidence:
                r['coverage'] = rubric.get(r['element'],{})
            results['geometry'][sid] = [dict(element=r['element'],view=v,location=[(b[0]+b[2])/2,(b[1]+b[3])/2])
                                        for r in evidence if r['status']=='fail' and r['coverage']
                                        for v,b in [next(iter(r['coverage'].items()))]]
            view,pid = mapping[sid]
            photo = photos[pid]
            model_hash = digest(original/f'{view}.png')
            for folder,lane in ((a.with_photo,'photo'),(a.without_photo,'blind')):
                receipt = read(folder/sid/'result.json')
                image_hashes = {view:model_hash}
                if lane=='photo':
                    if digest(ROOT/photo['file'])!=photo['sha256']:
                        raise ValueError(f'{pid}: photo changed')
                    image_hashes['real-photo'] = photo['sha256']
                if receipt['images'] != image_hashes:
                    raise ValueError(f'{sid}/{lane}: image mismatch')
                results[f'{lane}_visual'][sid] = [classify(r, strict=True) for r in receipt['surviving']]
                # Geometry may resolve a disputed visual lead, not supply it.
                results[f'{lane}_combined'][sid] = reconcile(
                    [classify(r, strict=True) for r in receipt['findings']],evidence)['confirmed']
    out = dict(split=a.split,key_sha256=digest(key),rubric_sha256=digest(regions),
               mapping_sha256=digest(HERE/'liveoak-photo-replay.json'),
               scores={lane: score(targets,finds) for lane,finds in results.items()}, predictions=results)
    write(a.output,out)
    print(json.dumps(out['scores'],indent=2))


if __name__=='__main__':
    main()
