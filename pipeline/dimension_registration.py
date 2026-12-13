"""Reconcile reviewed translations in a common frame, without imputing axes."""
from math import isfinite
from statistics import median


def resolve_offsets(observations, tolerance_in=3):
    if not isfinite(tolerance_in) or tolerance_in <= 0:
        raise ValueError('Invalid registration tolerance')
    axes = {}
    for axis in ('x', 'z'):
        by_source = {}
        for row in observations:
            values = row['offsets'].get(axis, [])
            if not all(isfinite(v) for v in values):
                raise ValueError(f'Non-finite offset on {axis}')
            if values:
                by_source.setdefault(row['source'], []).extend(values)
        values = [v for group in by_source.values() for v in group]
        spread = max(values) - min(values) if values else None
        axes[axis] = dict(bySource=by_source, spreadIn=spread,
                          accepted=len(by_source) >= 2 and spread is not None and spread <= tolerance_in)
    return dict(axes=axes, shiftIn=[median([median(v) for v in a['bySource'].values()])
                                   for a in axes.values()] if all(a['accepted'] for a in axes.values()) else None)
