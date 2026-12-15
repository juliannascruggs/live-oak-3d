"""Validate a pre-registered, evaluator-owned group assignment before a split is used."""
import hashlib
import json


def seal_assignments(rows, roster):
    """Return a content-bound roster, failing on unknown grouping or exposure."""
    if set(roster) != {row['house'] for row in rows}:
        raise ValueError('Roster must cover exactly the verified corpus')
    groups = {}
    result = []
    for row in rows:
        entry = roster[row['house']]
        group, split = entry['group'], entry['split']
        if not group or split not in {'dev', 'train', 'sealed'}:
            raise ValueError('Each house needs a reviewed parcel/plan-family group and split')
        if groups.setdefault(group, split) != split:
            raise ValueError('Parcel/plan family crosses splits')
        if split == 'sealed' and (row['split'] == 'dev' or entry.get('previously_exposed') is not False):
            raise ValueError('Cannot seal exposed or unreviewed evidence')
        result.append(dict(house=row['house'], group=group, split=split, sha256=row['sha256']))
    if len({r['group'] for r in result if r['split']=='sealed'}) != 10:
        raise ValueError('Need ten independent sealed groups')
    if sum(r['split']=='train' for r in result)<60:
        raise ValueError('Need at least sixty training houses in addition to sealed groups')
    ordered=sorted(result,key=lambda r:r['house'])
    digest=hashlib.sha256(json.dumps(ordered, sort_keys=True, separators=(',',':')).encode()).hexdigest()
    return {'sha256':digest,'assignments':ordered}
