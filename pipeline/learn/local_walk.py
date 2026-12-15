"""Private per-sheet browser previews. A local floor pass is not a house walk."""
import json
from pathlib import Path
import subprocess
import sys
import time

PIPE = Path(__file__).resolve().parents[1]


def preview(floor):
    # No cross-story pose, ceiling measurement, or roof is implied by this QA slab.
    return dict(name=f"Local floor preview · sheet {floor['raster_page']}",
                floors=[floor | dict(level=0,z=0,ceiling=8,stairs=[])],
                roofless_preview=True,release_ready=False)


def walk_sheet(path, out, deadline):
    floor=json.loads(path.read_text())
    out.mkdir()
    for name,data in [('house',preview(floor)),('site',{}),('facades',{})]:
        (out/f'{name}.json').write_text(json.dumps(data))
    timeout=min(35,deadline-time.monotonic())
    if timeout<=0:
        return dict(status='UNKNOWN',reason='Browser time budget')
    with (out/'walk.log').open('w') as log:
        try:
            result=subprocess.run([sys.executable,str(PIPE/'walkable_browser.py'),'walk-source',str(out)],
                                  stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
        except subprocess.TimeoutExpired:
            return dict(status='UNKNOWN',reason='Browser timed out')
    report=out/'walk_route.json'
    if not report.is_file():
        return dict(status='UNKNOWN',reason='No browser route receipt; see walk.log')
    row=json.loads(report.read_text())
    return dict(status='PASS' if result.returncode==0 else 'FAIL',reached=row['reached'],total=row['total'],
                first_w_ft=row['first_w_ft'],unreached_labels=len(row['unreached_labels']),
                blocked=[r['id'] for r in row['rooms'] if r['feet'] is None],
                scope='local floor only; room candidates, not independent room inventory')
