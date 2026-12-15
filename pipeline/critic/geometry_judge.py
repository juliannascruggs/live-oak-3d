"""Evidence adjudication and target scoring. Never read an answer key here."""


def matches(claim, target):
    bounds = target.get('coverage', {}).get(claim.get('view'))
    point = claim.get('location', ())
    return (claim.get('element') == target['element'] and bounds is not None and len(point) == 2
            and bounds[0] <= point[0] <= bounds[2] and bounds[1] <= point[1] <= bounds[3])


def reconcile(claims, evidence):
    result = dict(confirmed=[], rejected=[], unresolved=[])
    for claim in claims:
        statuses = {r['status'] for r in evidence if matches(claim, r)}
        verdict = {'fail'} == statuses and 'confirmed' or {'pass'} == statuses and 'rejected' or 'unresolved'
        result[verdict].append(claim)
    return result


def score(targets, predictions):
    if targets.keys() != predictions.keys():
        raise ValueError('incomplete or unexpected replay states')
    tp = fn = unmatched = control_alerts = 0
    for state, target in targets.items():
        # Multiple independently phrased observations at the same target are one detection.
        unique = {(p['element'],p['view'],tuple(p['location'])):p for p in predictions[state]}
        hit = any(target and matches(p,target) for p in unique.values())
        tp += hit
        fn += target is not None and not hit
        extra = sum(not (target and matches(p,target)) for p in unique.values())
        unmatched += extra
        control_alerts += target is None and extra > 0
    return dict(tp=tp, fn=fn, unmatched=unmatched, control_alerts=control_alerts,
                recall=tp/(tp+fn) if tp+fn else None,
                precision=tp/(tp+unmatched) if tp+unmatched else None)
