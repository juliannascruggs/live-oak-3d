"""Replay only prior scale passes from a private Austin run, with fresh scale checks."""
import argparse
import json
from pathlib import Path
import time

from round import build, challenge, read, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prior_evidence', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    prior = read(args.prior_evidence/'builds.json')
    args.output.mkdir(parents=True, exist_ok=False)
    results = {}
    for row in read(args.prior_evidence/'corpus.json')['accepted']:
        name = row['house']
        passed = {s['page']: s for s in prior.get(name, {}).get('raster', []) if s.get('scale_verified')}
        if not passed:
            continue
        if sha(Path(row['path'])) != row['sha256']:
            raise ValueError(f'Source PDF hash changed: {name}')
        pages = [sheet for sheet in row['pages'] if sheet['page'] in passed]
        picked = dict(row, pages=pages)
        out = args.output/name
        t0 = time.monotonic()
        built = build(picked, out, paired=True)
        checks, details = challenge(picked, built, out)
        result = dict(source_sha256=row['sha256'], elapsed_s=round(time.monotonic()-t0,2),
                      build=built, checks=checks, details=details)
        results[name] = result
        (args.output/'results.json').write_text(json.dumps(results,indent=2)+'\n')
        print(name, checks, [(s['page'],s.get('scale_verified'),s.get('wall_candidate_count'),s.get('metric_floor'))
                             for s in built.get('raster',[])], flush=True)
    assert sum(len(v['build'].get('raster', [])) for v in results.values()) == sum(
        1 for v in prior.values() for s in v.get('raster',[]) if s.get('scale_verified'))


if __name__=='__main__':
    main()
