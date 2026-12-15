"""Score coverage and matched swatches separately; unobserved is not correct."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from photo_finishes import delta_e


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run', type=Path)
    p.add_argument('--key',type=Path,default=Path(__file__).with_name('liveoak-finish-key.json'))
    a=p.parse_args()
    def load(path): return json.loads(path.read_text())
    finishes=load(a.run/'liveoak/finishes.json')
    def rgb(color): return [int(color[i:i+2],16) for i in (1,3,5)]
    rows={}
    for k,(color,family) in load(a.key)['surfaces'].items():
        found=finishes['finishes'].get(k)
        rows[k]=dict(hand=color,auto=found['color'] if found else None,
                     delta_e=round(delta_e(rgb(color),rgb(found['color'])),2) if found and color else None,
                     family_match=(family==found['family']) if family and found else None,
                     skipped=finishes['skipped'].get(k))
    colors=[r['delta_e'] for r in rows.values() if r['delta_e'] is not None]
    families=[r['family_match'] for r in rows.values() if r['family_match'] is not None]
    review={lane:load(a.run/f'finder-{lane}/summary.json') for lane in ('previous','hand','auto')}
    if any(set(r)!=set(review['auto']) or any('photo_appearance' not in v for v in r.values()) for r in review.values()):
        raise ValueError('Missing or failed review views')
    views=sorted(review['auto']); counts={k:sum(v['photo_appearance'] for v in r.values()) for k,r in review.items()}
    return dict(timestamp=datetime.now(timezone.utc).isoformat(),kind='photo-finish-extraction',
                answer_key_sha256=sha256(a.key.read_bytes()).hexdigest(),surfaces=rows,
                color_scored=len(colors), total_targets=len(rows),mean_delta_e=round(mean(colors),2) if colors else None,
                family_hits=sum(families),family_scored=len(families),views=views,appearance_flags=counts,
                houses={f.parent.name:load(f) for f in sorted(a.run.glob('*/receipt.json'))})

if __name__=='__main__': print(json.dumps(main(),indent=2))
