#!/usr/bin/env python3
"""scoreboard.py -- training signal. Runs parse_plan_pdf + validate on every house in training/houses/.
Run: uv run -q --with pymupdf --with shapely python pipeline/scoreboard.py [--houses a,b] [--no-write]
Metrics per house: label_recall (room labels inside exactly one parsed polygon / all labels),
area_err (median |parsed-key|/key over dimension texts inside a parsed room), wall_overlaps, reach_pass,
doorless rooms, runtime. Appends one JSON line to pipeline/scoreboard.jsonl; prints table + delta vs previous.
R13 ratchet: keep a parser change only if mean label_recall and mean area_err don't get worse."""
import os, sys, json, glob, subprocess, time, statistics, datetime, io, contextlib
from shapely.geometry import Polygon, Point
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

def find_pdf(plans):
    c = [f for f in glob.glob(os.path.join(plans, '*.[pP][dD][fF]')) if 'record set' in os.path.basename(f).lower()]
    return sorted(c)[0] if c else None

def validate_metrics(d):
    import validate
    validate.RESULTS.clear()
    house = validate.load(d, 'house.json')
    with contextlib.redirect_stdout(io.StringIO()):
        validate.chk_walls(house); validate.chk_reach(house); validate.chk_doors(house)
    import re
    out = {}
    for n, name, st, det in validate.RESULTS:
        if 'overlap' in name: out['wall_overlaps'] = int(re.match(r'(\d+) overlapping', det).group(1)) if st == 'FAIL' else 0
        elif 'reachable' in name: out['reach_pass'] = st == 'PASS'
        elif 'have door' in name: out['doorless'] = len(re.findall(r'L\d+:', det)) if st == 'FAIL' else 0
    return out

def room_metrics(d):
    h = json.load(open(os.path.join(d, 'house.json')))
    tot = ok = 0; errs = []; nrooms = 0
    for f in h['floors']:
        polys = [Polygon(r['poly']).buffer(0) for r in f['rooms']]; nrooms += len(polys)
        for l in f['labels']:
            tot += 1; p = Point(l['at'])
            ok += sum(1 for g in polys if g.contains(p)) == 1
        for r in f['rooms']:  # key = room-sized dim text (both sides >=5 ft) -- window/door sizes like 4x2 are excluded
            ks = [d for d in h['answer_key'] if d['level'] == f['level'] and min(d['w'], d['d']) >= 5 and polys[f['rooms'].index(r)].contains(Point(d['at']))]
            if len(ks) == 1: errs.append(abs(r['area_sf'] - ks[0]['area']) / ks[0]['area'])
    # answer-key dims that fell in no room count as 100% error
    return dict(label_recall=round(ok / tot, 4) if tot else None, labels=tot, rooms=nrooms,
                area_err=round(statistics.median(errs), 4) if errs else None, area_n=len(errs))

def run(houses=None):
    res = {}
    for hd in sorted(glob.glob(os.path.join(ROOT, 'training', 'houses', '*'))):
        if not os.path.isdir(os.path.join(hd, 'plans')): continue
        slug = os.path.basename(hd).split('-')[1]
        if houses and slug not in houses: continue
        pdf = find_pdf(os.path.join(hd, 'plans'))
        if not pdf: continue
        out = os.path.join(HERE, 'out', slug); t = time.time()
        p = subprocess.run(['uv', 'run', '-q', '--with', 'pymupdf', '--with', 'shapely', 'python', os.path.join(HERE, 'parse_plan_pdf.py'), pdf, out], capture_output=True, text=True)
        m = dict(runtime_s=round(time.time() - t, 1))
        if p.returncode: m['error'] = p.stderr[-300:]; res[slug] = m; continue
        m.update(room_metrics(out)); m.update(validate_metrics(out)); res[slug] = m
    return res

def mean(res, k):
    v = [m[k] for m in res.values() if m.get(k) is not None]
    return round(sum(v) / len(v), 4) if v else None

def main():
    houses = sys.argv[sys.argv.index('--houses') + 1].split(',') if '--houses' in sys.argv else None
    res = run(houses)
    try: gh = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    except Exception: gh = '?'
    dirty = bool(subprocess.run(['git', 'status', '--porcelain', 'pipeline/parse_plan_pdf.py'], capture_output=True, text=True, cwd=ROOT).stdout.strip())
    mn = {k: mean(res, k) for k in ('label_recall', 'area_err', 'wall_overlaps', 'doorless', 'runtime_s')}
    mn['reach_pass'] = sum(1 for m in res.values() if m.get('reach_pass'))
    rec = dict(ts=datetime.datetime.now().isoformat(timespec='seconds'), git=gh + ('+dirty' if dirty else ''), houses=res, mean=mn)
    jl = os.path.join(HERE, 'scoreboard.jsonl'); prev = None
    if os.path.exists(jl):
        L = [x for x in open(jl).read().splitlines() if x.strip()]
        L = [json.loads(x) for x in L]
        kept = [x for x in L if '+dirty' not in x['git']]  # ratchet baseline = last clean (committed) run
        prev = kept[-1] if kept else (L[-1] if L else None)
    if '--no-write' not in sys.argv:
        open(jl, 'a').write(json.dumps(rec) + '\n')
    cols = ['label_recall', 'area_err', 'wall_overlaps', 'reach_pass', 'doorless', 'rooms', 'runtime_s']
    print(f"{'house':<10}" + ''.join(f'{c:>14}' for c in cols))
    for s, m in list(res.items()) + [('MEAN', mn)]:
        print(f'{s:<10}' + ''.join(f"{str(m.get(c)):>14}" for c in cols))
    if prev:
        print(f"delta vs {prev['git']} :", {k: (None if mn[k] is None or prev['mean'].get(k) is None else round(mn[k] - prev['mean'][k], 4)) for k in mn})
        a, b = prev['mean'], mn
        worse = (b['label_recall'] or 0) < (a['label_recall'] or 0) - 1e-9 or (b['area_err'] is not None and a['area_err'] is not None and b['area_err'] > a['area_err'] + 1e-9)
        print('RATCHET:', 'REGRESSED -> revert' if worse else 'OK (keep)')
    return rec

if __name__ == '__main__': main()
