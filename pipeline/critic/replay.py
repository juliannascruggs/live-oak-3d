"""Render frozen replay pairs from the source repository, never the live site."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args],text=True).strip()

FOCUSED = {'parapet':['roof-edge'], 'slab-edge':['story-edge'], 'foundation':['perimeter-base'],
           'landing':['courtyard-close','stair-interior'], 'fence':['parking-side','parking-rear'],
           'approach':['approach-close'], 'desk':['desk-close'],
           'fence-grade':['front-fence-close'], 'stair-wall-head':['courtyard-close']}

def capture(job, output, *, focused=False):
    row,state=job
    rev=row.get('bad') or row['fixed']+'^'
    if state=='control' and row.get('control')!='clip-landing': rev=row['fixed']
    sha=git('rev-parse',rev)
    if shutil.disk_usage(ROOT).free < 10*1024**3: raise RuntimeError('less than 10 GiB available')
    dst=output/(row['id']+'-'+state)
    with tempfile.TemporaryDirectory(prefix='critic-tree-') as tmp:
        tree=Path(tmp)/'tree'
        git('worktree','add','--detach','--quiet',str(tree),sha)
        try:
            if row.get('control')=='clip-landing' and state=='control':
                path=tree/'app/plan-data.js'
                text,n=re.subn(r'("landing":\s*\[\s*36\.0,\s*)-16\.91666667',r'\g<1>-14.91666667',path.read_text())
                if n!=1: raise ValueError('landing control did not apply exactly once')
                path.write_text(text)
            extra = ['--geometry', *FOCUSED[row['id']]] if focused else []
            views = list(dict.fromkeys(row['views'] + row.get('extra_views', [])))
            subprocess.run([sys.executable,str(HERE/'render.py'),'--app',str(tree/'app'),'--output',str(dst),*extra,*views],check=True)
            (dst/'source.txt').write_text(sha+(' (locally clipped control)' if row.get('control') and state=='control' else '')+'\n')
        finally: git('worktree','remove','--force',str(tree))

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('output',type=Path); p.add_argument('--only',nargs='+'); p.add_argument('--focused',action='store_true'); a=p.parse_args()
    config=json.loads((HERE/'answer_key.json').read_text())
    rows=[r for r in config['cases'] if not r.get('unscored') and (not a.only or r['id'] in a.only)]
    jobs=[(r,s) for r in rows for s in ('bad','control')]
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda j:capture(j,a.output.resolve(),focused=a.focused),jobs))

if __name__=='__main__': main()
