"""Bounded shadow experiments; a candidate cannot change the evaluator."""
import math

HIGHER = {'wall_recall', 'room_label_recall', 'reach'}
LOWER = {'room_area_error'}
REQUIRED = HIGHER | LOWER


def decide(before, after):
    blockers, gains = [], []
    if not before or set(before) != set(after):
        blockers.append('House cohort changed')
    for house in sorted(set(before) & set(after)):
        a,b = before[house],after[house]
        def block(why):
            blockers.append(f'{house}: {why}')
        if not a['source'] or a['source'] != b['source']:
            block('source changed')
        if a['controls'] != b['controls']:
            block('measurement controls changed')
        if set(a['checks']) != set(b['checks']):
            block('check roster changed')
        for k,v in a['checks'].items():
            w = b['checks'].get(k)
            if w not in {'PASS','FAIL','UNKNOWN'} or (v!=w and w!='PASS'):
                block(f'{k} lost evidence or regressed')
        changed = a['geometry'] != b['geometry']
        for k in sorted(REQUIRED):
            x,y = a['metrics'].get(k), b['metrics'].get(k)
            valid = lambda n: type(n) in (float,int) and math.isfinite(n) and n>=0 and (k not in HIGHER or n<=1)
            if not valid(x) or not valid(y):
                if changed or (valid(x) and not valid(y)):
                    block(f'{k} not paired and scoreable')
                continue
            if not a['controls'].get(k):
                if changed or x!=y:
                    block(f'{k} has no frozen source controls')
                continue
            if x!=y:
                if (y>x)==(k in HIGHER):
                    if changed and k=='wall_recall':
                        gains.append(f'{house}: {k} improved')
                else:
                    block(f'{k} regressed')
    if not gains:
        blockers.append('No measured primary gain')
    return dict(status='reverted' if blockers else 'kept_in_shadow', blockers=blockers, gains=gains)


def propose(results):
    """One allowlisted hypothesis; never pass sealed rows to the proposer."""
    if any(not s.get('metric_floor') and s.get('scale_verified')
           for r in results.values() if r['split'] in {'dev','train'}
           for s in r['measurement'].get('raster', [])):
        return dict(rule='paired-wall-faces', category='calibrated_scan_without_enclosed_wall_bands',
                    primary='wall_recall')
    return None


def experiment(rows, builds, results, evidence, enabled, sealed, review, build, challenge, read, dump, deadline):
    from pathlib import Path
    import time
    from evidence_metrics import score_controls, fingerprint

    def held(reason, **extra):
        return dict(status='held',reason=reason,**extra)

    if not enabled:
        return held('Self-fix not requested')
    if not sealed:
        return held('No reviewed sealed split; no candidate ran')
    if not {'4513-hank-ave','4700-banister-ln'} <= set(builds):
        return held('Hank and Banister must both be present')
    proposal = propose(results)
    if not proposal:
        return held('No supported fix for the measured training failures')
    if review.get('status')!='ran':
        return held('Advisory challenger did not complete', proposal=proposal)
    controls_path=Path(evidence).parents[2]/'austin-independent-controls.json'
    if not controls_path.is_file():
        return held('Missing evaluator-owned source controls',proposal=proposal)
    controls=read(controls_path)
    if controls.get('split_sha256')!=sealed['sha256']:
        return held('Source controls do not match the sealed roster',proposal=proposal)
    if any(r['house'] not in controls.get('houses',{}) or
           controls['houses'][r['house']].get('pdf_sha256')!=r['sha256'] for r in rows):
        return held('Independent controls do not cover the entire frozen cohort',proposal=proposal)
    # No production or previous-run writes. Keep candidate evidence even on rejection.
    trial=evidence/'candidate'
    trial.mkdir()
    before,after={},{}
    raw={}
    def measure(r,b,result,d):
        guide=controls['houses'][r['house']]
        checks,_=result
        model=read(d/'house.json') if b.get('sha256') else None
        metrics=score_controls(model,guide)
        if model:
            model.pop('runtime_s', None)  # Not geometry; varies between fresh replays.
        return dict(source=r['sha256'],geometry=fingerprint(model) if model else None,checks=checks,
                    metrics=metrics,controls={k:fingerprint(guide) for k in REQUIRED})
    for r in rows:
        if time.monotonic()>deadline:
            dump(trial/'results.json',raw)
            return held('Replay expired before covering every house',proposal=proposal)
        name=r['house']
        b=builds[name]
        before[name]=measure(r,b,(results[name]['checks'],results[name]['measurement']),evidence/name)
        candidate=build(r,trial/name,paired=True)
        checks,detail=challenge(r,candidate,trial/name)
        raw[name]=dict(build=candidate,checks=checks,measurement=detail)
        after[name]=measure(r,candidate,(checks,detail),trial/name)
    dump(trial/'results.json',raw)
    dump(trial/'paired.json',dict(before=before,after=after))
    verdict=decide(before,after)
    # The evaluator must bind the owner acceptance receipt to this exact trial.
    pair_id = fingerprint(dict(before=before,after=after))
    control = controls.get('live_oak', {})
    if (control.get('pair_sha256') != pair_id or control.get('walk_before') != [27,27]
            or control.get('walk_after') != [27,27] or control.get('dxf_before') != [24,3,7]
            or control.get('dxf_after') != [24,3,7]
            or not control.get('named_rows_identical')):
        verdict['blockers'].append('No bound, non-regressing Live Oak browser walk and DXF acceptance receipt')
        verdict['status']='reverted'
    reason = ('Candidate kept in this private run only' if verdict['status']=='kept_in_shadow'
              else 'Candidate did not clear every protected check; baseline retained')
    return verdict | dict(reason=reason, proposal=proposal, pair_sha256=pair_id,
                          selected='candidate' if verdict['status']=='kept_in_shadow' else 'baseline')
