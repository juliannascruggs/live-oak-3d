"""Explain legacy label failures without changing the benchmark predicate."""
from collections import Counter
import re
from shapely.geometry import LineString, Point, Polygon

OUTDOOR = re.compile(r'\b(?:PORCH|PATIO|DECK|BALCONY|TERRACE)\b', re.I)


def audit_labels(floors):
    rows = []
    for floor in floors:
        outline = Polygon(floor['outline'])
        rooms = [(r, Polygon(r['poly'], r.get('holes', []))) for r in floor['rooms']]
        rooms = [(r, p) for r, p in rooms if p.is_valid]
        walls = [LineString([w['a'], w['b']]).buffer(w['t']/2, cap_style=2) for w in floor['walls']]
        for label in floor['labels']:
            point = Point(label['at'])
            hits = [r for r, p in rooms if p.covers(point)]
            distance = min((p.distance(point) for _, p in rooms), default=None)
            assigned = sum(label['text'] in r.get('labels', []) for r in hits)
            kind = ('outdoor_scope' if OUTDOOR.search(label['text']) else
                    'overlap' if len(hits) > 1 else 'uncovered' if not hits else
                    'matched' if assigned else 'text_not_assigned')
            rows.append(dict(level=floor['level'], page=(re.search(r':p(\d+):', label.get('src', '')) or [None, None])[1],
                text=label['text'], label_type=label['name'], at=label['at'], kind=kind, polygon_hits=len(hits),
                matching_text_hits=assigned, outline_contains=outline.covers(point),
                wall_ink_contains=any(w.covers(point) for w in walls),
                nearest_room_ft=None if distance is None else round(distance, 4)))
    counts = dict(Counter(r['kind'] for r in rows))
    indoor = [r for r in rows if r['kind'] != 'outdoor_scope']
    verdict = 'UNKNOWN' if not indoor else 'PASS' if all(r['kind']=='matched' for r in indoor) else 'FAIL'
    return verdict, dict(legacy_matched=sum(r['polygon_hits']==1 for r in rows), counts=counts, labels=rows)
