"""Run the real-photo finder on a frozen render batch; keep failures explicit."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from finder import inspect, write

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def current_jobs(index, renders, ids):
    if ids is not None and set(ids) - index.keys():
        raise ValueError('unknown photo ID')
    return {pid: (pid, renders / f'{pid}.png', pid) for pid in index if ids is None or pid in ids}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('renders',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--only',nargs='+')
    p.add_argument('--workers',type=int,default=4,choices=range(1,7))
    p.add_argument('--replay-map',type=Path,help='Frozen state -> [view, photo ID] mapping; no truth labels')
    p.add_argument('--without-photo', action='store_true',help='Run v3 on the exact same replay render, without its reference')
    a = p.parse_args()
    if a.without_photo and not a.replay_map:
        p.error('--without-photo requires --replay-map')
    if a.replay_map and a.only:
        p.error('use --only for current photos, not replay states')
    index = {x['id']:x for x in json.loads((ROOT/'pipeline/photo_index.json').read_text())}
    jobs = (current_jobs(index,a.renders,a.only) if not a.replay_map else
            {state:(view,a.renders/state/f'{view}.png',pid)
             for state,(view,pid) in json.loads(a.replay_map.read_text()).items()})
    sources = {pid: ROOT/index[pid]['file'] for _,_,pid in jobs.values()}
    for pid,path in sources.items():
        if sha256(path.read_bytes()).hexdigest()!=index[pid]['sha256']:
            raise ValueError(f'changed photo: {pid}')
    a.output.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(Path.home()/'.hermes/hermes-agent'))
    write(a.output/'run.json',{'review_code_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'jobs':{state: {'view':view,'photo':pid,'model':str(path.resolve())} for state,(view,path,pid) in jobs.items()}})
    def job(item):
        state,(view,path,pid) = item
        try:
            result = inspect({view:path},3,a.output/state,photo=None if a.without_photo else sources[pid])
        except Exception as e:
            print(f'{state}: {type(e).__name__}: {e}',flush=True)
            return state, {'error_type':type(e).__name__,'error':str(e)}
        status={k:len(result[k]) for k in ('findings','surviving','photo_appearance','photo_needs_geometry') if k in result}
        print(state,status,flush=True)
        return state,status
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        statuses = dict(pool.map(job,jobs.items()))
    write(a.output/'summary.json',statuses)
    return int(any('error' in status for status in statuses.values()))


if __name__=='__main__':
    sys.exit(main())
