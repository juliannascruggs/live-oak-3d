"""Independent permit picks and current, per-opening photo corroboration."""
import json
from pathlib import Path

from photo_crosscheck import ROOT, digest, inputs


def load(app, report_path):
    picks = json.loads((ROOT/'pipeline/permit_opening_audit.json').read_text())
    mapping = {r['opening_id']: r for r in json.loads((ROOT/'pipeline/photo_map.json').read_text())}
    photos, items, snapshot = inputs(app)
    by_id = {p['id']: p for p in photos}
    controls = json.loads((ROOT/'pipeline/cameras/liveoak-controls.json').read_text())
    # P16 is another export of P02; see pipeline/cameras/README.md.
    duplicates = {p:r['resized_from'] for p,r in controls.items() if 'resized_from' in r} | {'P16':'P02'}
    report = json.loads(report_path.read_text()) if report_path.is_file() else {}
    fresh = report.get('snapshot') == snapshot and set(report.get('items', {})) == set(items)
    evidence = {}
    for key, pick in picks.items():
        row = mapping.get(key, {})
        pos = row.get('plan_position', {})
        sheet = Path(pick['sheet'])
        citation = (sheet.parent == Path('source/pages') and pos.get('citation') == pick['sheet']
                    and pos.get('source') == 'Permit plan' and row.get('floor') == pick['floor']+1
                    and pos.get('wall_index') == pick['wall'] and (ROOT/sheet).is_file()
                    and digest(ROOT/sheet) == pick['sha256'])
        results = report['items'][key]['results'] if fresh and key in items else {}
        views = items.get(key, {}).get('views', [])
        confirmed = set()
        if not any(results.get(p, {}).get('status') == 'FAIL' for p in views):
            for p in views:
                result = results.get(p, {})
                if result.get('status') == 'PASS' and result.get('reason', '').strip():
                    confirmed.add(by_id[duplicates.get(p, p)]['sha256'])
        evidence[key] = dict(floor=pick['floor'], wall=pick['wall'], span=pick['span'],
                             citationVerified=citation, confirmedPhotos=sorted(confirmed))
    return evidence
