"""Summarize fresh round receipts; plan-graph results never count as walks."""
from collections import Counter

from first_failure import classify


def funnel(rows, builds, results, evidence):
    groups = {}
    for row in rows:
        k = row['house']
        build, result = builds[k], results[k]
        m, checks = result['measurement'], result['checks']
        kind = 'Vector' if build.get('vector_pages') or not build.get('raster') and any(
            p['kind']=='floor_plan' and p['method']=='pdf_text' and p['vector'] for p in row['pages']) else 'Scan/outline'
        keys = build.get('artwork') or tuple(s.get('artwork_sha256') for s in sorted(
            build.get('raster', []), key=lambda s:s['page']))
        group = (kind, tuple(keys) if keys and all(keys) else (row['sha256'],))
        model = (evidence/k/'house.json').is_file() and m.get('automatic_eligible', True)
        verified = model and all(checks[x]=='PASS' for x in ('dimensions','closed_rooms','level_count'))
        floors = m.get('native_floor_walks', []) if kind=='Vector' else [
            s['browser_floor_walk'] for s in m.get('raster_evidence_checks', {}).values()]
        floor_ok = verified and floors and all(w['status']=='PASS' for w in floors)
        walk = m.get('reviewed_house_walk') or m.get('native_house_walk') or {}
        stages = (True, model, verified, bool(floor_ok), bool(walk.get('attempted')), checks['whole_house_walk']=='PASS')
        groups.setdefault(group, []).append((row, stages, classify(build,result,evidence/k,None), walk))
    lines = ['# Browser walk funnel', '', f'{len(rows)} cached permit sets; {len(groups)} distinct observed plan groups.',
             'The same grouped denominator is used for each row. Floor walks are separate diagnostics, not prerequisites for counting a completed whole-house receipt.',
             '', '| Stage | Vector | Scan/outline | Total |', '| --- | ---: | ---: | ---: |']
    for i, label in enumerate(('Cached permit sets','Floor model built','All floors closed and scale-verified',
                               'All isolated floors walked','Whole-house walk attempted','Strict whole-house pass')):
        c = Counter(kind for (kind,_), records in groups.items() if any(r[1][i] for r in records))
        lines.append(f'| {label} | {c["Vector"]} | {c["Scan/outline"]} | {sum(c.values())} |')
    lines += ['', '## Strict pass addresses (one row per distinct plan)', '']
    for records in groups.values():
        passed = [f'{r[0]["address"]} ({r[3]["reached"]}/{r[3]["total"]})' for r in records if r[1][-1]]
        if passed:
            lines.append('- '+ '; '.join(passed))
    failures = Counter(c for records in groups.values() if not any(r[1][-1] for r in records) for c in {records[0][2][0]})
    lines += ['', '## First observed blocker per distinct plan', '']
    lines.extend(f'- {name}: {count}' for name,count in failures.most_common())
    lines += ['', '| Record | First observed blocker |', '| --- | --- |']
    for records in groups.values():
        for row, _, (name, reason), _ in records:
            reason = reason.replace('|', r'\|')
            lines.append(f'| {row["address"]} | {name}: {reason} |')
    return '\n'.join(lines)+'\n'
