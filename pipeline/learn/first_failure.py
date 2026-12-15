"""Read first observed impediment from completed, hash-bound private rounds."""
import argparse
from collections import Counter
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def classify(build, result, folder, vector_walk):
    checks, m = result['checks'], result['measurement']
    sheets = build.get('raster', [])
    if build.get('deferred'):
        return 'Not attempted', build['reason']
    if build['status'] == 'FAIL':
        return 'Vector geometry', build['reason'] + ' (build.log)'
    if not sheets and build['status'] == 'UNKNOWN':
        audit = folder/'scan-discovery.json'
        rows = read(audit) if audit.is_file() else []
        if any('budget' in r.get('reason','').lower() for r in rows):
            return 'Sheet discovery budget', 'Did not finish searching all pages'
        if any(r.get('candidates') for r in rows):
            return 'Ambiguous sheets', 'Discovery saw candidates but did not select a unique floor'
        return 'No usable sheet found', ('OCR did not identify a unique floor' if rows else 'No floor indexed; no page qualified for scan discovery')
    if build['status'] in {'UNKNOWN','PARTIAL'}:
        open_pages = [s for s in sheets if not s.get('metric_floor')]
        for sheet in open_pages:
            p = f"p{sheet['page']}"
            if not sheet.get('scale_verified'):
                return 'Scale', f"{p}: {sheet.get('scale_control', {}).get('reason') or sheet.get('reason') or 'no corroborated metric scale'}"
            if not sheet.get('closed_proposal'):
                return 'Exterior closure', f'{p}: no closed shell and cells'
            return 'Room geometry', f'{p}: verified scale but no usable metric floor'
        return 'Story coverage', 'Partial floor set; expected levels not all verified'
    if checks['level_count'] == 'FAIL':
        return 'Story coverage', 'Fresh model does not match expected level count'
    if not m.get('all_floor_sheets_measured') and checks['dimensions'] != 'PASS':
        return 'Scale', 'No independent native dimension agreement'
    if checks['closed_rooms'] != 'PASS':
        return 'Room geometry', 'Missing closed, valid room polygons'
    walk = m.get('reviewed_house_walk') or m.get('native_house_walk') or vector_walk
    if checks['stairs'] == 'FAIL' and not walk:
        return 'Stairs', 'Multi-story model lacks a modeled connection'
    if walk:
        if walk.get('status') == 'UNKNOWN':
            return 'Walk not verified', walk.get('reason','No usable browser route')
        if walk.get('reached') != walk.get('total'):
            return 'Walk connectivity', f"Browser reached {walk.get('reached')}/{walk.get('total')} reconstructed targets; see route for blockers"
        missed = walk.get('unreached_labels')
        if missed:
            return 'Labels', f'{len(missed) if isinstance(missed,list) else missed} recognized labels not reached in browser'
        if walk.get('first_w_ft', 0)<3:
            return 'Walk connectivity','Initial browser W movement under 3 ft'
        if walk.get('stair_traversal') is False:
            return 'Stairs', 'No continuous route via intermediate elevation'
        if walk.get('strict_verified'):
            return 'Strict preview pass', 'All reconstructed targets and labels reached; not a release'
        if walk.get('status') == 'FAIL':
            return 'Browser check failed', 'Browser did not exit successfully; see walk.log'
        return 'Walk not verified', 'Raw walk exists; continuous stair traversal not independently checked'
    if m.get('all_floor_sheets_measured'):
        return 'Stairs/registration unverified', 'Measured local floor frames only; no whole-house route'
    if checks['room_label_coverage']=='FAIL':
        return 'Labels', f"{m['matched_parser_room_labels']}/{m['parser_room_labels']} native labels in one room polygon; no browser receipt"
    return 'Walk not verified', 'No whole-house browser receipt; plan graph is not a walk'


def load(run):
    e = run/'evidence'
    c,b,r = [read(e/f'{key}.json') for key in ('corpus','builds','results')]
    rows = {v['house']:v for v in c['accepted']}
    assert set(rows) == set(b) == set(r) and len(rows)==len(c['accepted'])
    return rows,b,r


def vector_route(folder):
    p = folder/'walk_route.json'
    return read(p) if p.is_file() else None


def route_evidence(route, *, story_heights=None):
    if route is None:
        return None
    rooms = route.get('rooms', [])
    if story_heights is None:  # Legacy external replay; no model datums available.
        traversal = any(len({round(p[1], 2) for p in r.get('path', [])}) >= 4
                        for r in rooms if r['level'] > 0 and r.get('feet'))
    elif len(story_heights) <= 1:
        traversal = None
    else:
        start = story_heights[0]
        spawn = route.get('spawn')
        traversal = bool(spawn and abs(spawn[1]-start) <= .18 and all(any(
            (path := r.get('path')) and abs(path[0][1]-start) <= .18
            and abs(path[-1][1]-top) <= .18
            and len({round(p[1], 2) for p in path if bottom+.18 < p[1] < top-.18}) >= 2
            for r in rooms if r['level'] == level and r.get('feet'))
            for level, (bottom, top) in enumerate(zip(story_heights, story_heights[1:]), 1)))
    return route | {'stair_traversal':traversal, 'strict_verified': bool(traversal is not False and
        route.get('status', 'PASS') == 'PASS' and route['total'] and route['reached']==route['total'] and
        not route['unreached_labels'] and route['first_w_ft']>=3)}


def report(baseline, current, staywell=None):
    old,ob,orr = load(baseline)
    new,nb,nrr = load(current)
    assert {k:v['sha256'] for k,v in old.items()} == {k:v['sha256'] for k,v in new.items()}
    def stage(run,k,b,r):
        e = run/'evidence'
        vector = vector_route(e/'vector-walk-replay'/k/'whole')
        local = vector_route(e/k/'walk-whole-house')
        retest = vector_route(staywell/k/'walk') if staywell and run == current else None
        if retest is not None:
            local = retest
        if (local is not None and 'reviewed_house_walk' in r['measurement'] and
            (retest is not None or 'strict_verified' not in r['measurement']['reviewed_house_walk'])):
            if retest is None:
                local['status'] = r['measurement']['reviewed_house_walk']['status']
            r = r | {'measurement': r['measurement'] | {'reviewed_house_walk': route_evidence(local)}}
        category,reason = classify(b,r,e/k,route_evidence(vector))
        return category,reason.replace('|','\\|')
    before,after = Counter(),Counter()
    lines = []
    for k, row in new.items():
        a, why = stage(baseline,k,ob[k],orr[k]); b, newwhy = stage(current,k,nb[k],nrr[k])
        recovery = current/'evidence'/k/'native-discovery.json'
        if a=='No usable sheet found' and recovery.is_file():
            candidates = read(recovery)
            if sum(bool(r.get('candidates')) for r in candidates) >= 2 and all(not r.get('reason') for r in candidates):
                a, why = 'Native title missed', 'Collector did not recognize the native floor titles; fallback previously checked scans only'
        before[a]+=1; after[b]+=1
        lines.append(f"| {row['address']} | {row['folderrsn']} | {a}: {why} | {b}: {newwhy} |")
    summary = [f'| {k} | {before[k]} | {after[k]} |' for k in sorted(before.keys()|after.keys(),key=lambda k:(-before[k],k))]
    return '\n'.join(['# First failing step — Austin reconstruction','',
        f'{len(new)} identical PDF hashes, {baseline.name} → {current.name}. Private evaluation only.',
        'Order: sheet selection → scale/geometry → stories/rooms → stairs → browser/labels. When no geometry builds, the recorded build blocker takes precedence. “Unverified” is not a failure assertion. No causal door diagnosis inferred from a route alone.',
        'Whole-house tests were not a paired census: the baseline includes a separate native browser replay, the rerun uses its reviewed local routes, and the two Staywell rows use fresh targeted label retests. Do not compare strict passes as a corpus-wide conversion rate.' if staywell else 'Whole-house testing is limited to available browser receipts.',
        '', '| First observed blocker | Before | After |','| --- | ---: | ---: |',*summary,
        '', '| Record | City case ID | Before: first observed blocker | After: first observed blocker |',
        '| --- | --- | --- | --- |',*lines,''])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline',type=Path)
    parser.add_argument('current',type=Path)
    parser.add_argument('--staywell-retest', type=Path, help='Fresh, separately executed Staywell browser receipts')
    args=parser.parse_args()
    (args.current/'funnel.md').write_text(report(args.baseline,args.current,args.staywell_retest))
