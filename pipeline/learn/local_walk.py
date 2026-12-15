"""Private per-sheet browser previews. A local floor pass is not a house walk."""
import json
from pathlib import Path
import subprocess
import sys
import time

PIPE = Path(__file__).resolve().parents[1]
# The browser's real collision search can take >180s on dense two-story
# scenes. Keep this finite, and still respect the scheduled round deadline.
WHOLE_HOUSE_TIMEOUT = 360


def preview(floor):
    # No cross-story pose, ceiling measurement, or roof is implied by this QA slab.
    return dict(name=f"Local floor preview · sheet {floor['raster_page']}",
                floors=[floor | dict(level=0,z=0,ceiling=8,stairs=[])],
                roofless_preview=True,release_ready=False)


def walk_sheet(path, out, deadline):
    return walk_preview(preview(json.loads(path.read_text())), out, deadline,
                        'local floor only; room candidates, not independent room inventory')


def walk_preview(house, out, deadline, scope, *, timeout_cap=35):
    out.mkdir()
    for name,data in [('house',house),('site',{}),('facades',{})]:
        (out/f'{name}.json').write_text(json.dumps(data))
    timeout=min(timeout_cap,deadline-time.monotonic())
    if timeout<=0:
        return dict(status='UNKNOWN',reason='Browser time budget')
    with (out/'walk.log').open('w') as log:
        try:
            result=subprocess.run([sys.executable,str(PIPE/'walkable_browser.py'),'walk-source',str(out)],
                                  stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
        except subprocess.TimeoutExpired:
            return dict(status='UNKNOWN',reason='Browser timed out', attempted=True)
    report=out/'walk_route.json'
    if not report.is_file():
        return dict(status='UNKNOWN',reason='No browser route receipt; see walk.log', attempted=True)
    row=json.loads(report.read_text())
    from first_failure import route_evidence
    status = 'PASS' if result.returncode == 0 else 'FAIL'
    evidence = route_evidence(row | {'status': status}, story_heights=[f['z'] for f in house['floors']])
    return dict(status=status, attempted=True, stair_traversal=evidence['stair_traversal'],
                strict_verified=evidence['strict_verified'], reached=row['reached'],total=row['total'],
                first_w_ft=row['first_w_ft'],unreached_labels=len(row['unreached_labels']),
                blocked=[r['id'] for r in row['rooms'] if r['feet'] is None],
                scope=scope)
