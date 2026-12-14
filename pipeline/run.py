#!/usr/bin/env python3
"""Run Live Oak generation and QA. Use uv with ezdxf, shapely, matplotlib,
Pillow, requests and playwright installed (plus Playwright Chromium)."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HERMES_PY = str(Path.home() / '.hermes/hermes-agent/venv/bin/python')  # read_photos needs Hermes' vision tools
STATUSES = ('PASS', 'FAIL', 'SKIP')


def counts(statuses):
    counter = Counter(statuses)
    return {status: counter[status] for status in STATUSES}


def validation(stdout):
    rows = re.findall(r'^\s*\d+ (PASS|FAIL|SKIP)\s+(.+?) -- (.*)$', stdout, re.M)
    total = re.search(r'^TOTAL PASS=(\d+) FAIL=(\d+) SKIP=(\d+)$', stdout, re.M)
    combined = counts(status for status, _, _ in rows)
    if not total or list(combined.values()) != [int(n) for n in total.groups()]:
        raise RuntimeError('Validator did not emit a complete result')
    acceptance, checks = [], []
    for status, name, detail in rows:
        match = re.match(r'ACC#\s*(\d+) ', name)
        if match:
            acceptance.append(dict(id=int(match[1]), status=status, detail=detail))
        else:
            checks.append(status)
    return dict(total=combined, checks=counts(checks), acceptance_counts=counts(a['status'] for a in acceptance), acceptance=acceptance)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name', nargs='?', default='liveoak', choices=['liveoak'], help='configured project (parser currently targets Live Oak)')
    args = parser.parse_args()
    out = HERE / 'out' / args.name
    out.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    report = dict(name=args.name, stages={}, renders=[], validator=None, status='error')

    def stage(name, script, *arguments, allowed=(0,), python=None, env=None):
        tick = perf_counter()
        log = out / f'{name}.log'
        row = report['stages'][name] = dict(log=str(log.relative_to(ROOT)))
        try:
            with log.open('w') as stream:
                result = subprocess.run([python or sys.executable, '-u', str(HERE / script), *map(str, arguments)], cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
            row['exit_code'] = result.returncode
            if result.returncode not in allowed:
                raise RuntimeError(f'{name}: exit {result.returncode}; see {log}')
            return log.read_text()
        finally:
            row['seconds'] = round(perf_counter() - tick, 3)
            print(f"{name}: {row['seconds']:.3f}s (exit {row.get('exit_code', 'n/a')})", flush=True)

    try:
        stage('parse_plan', 'parse_plan.py', env={**os.environ, 'PLAN_OUTPUT': str(out)})
        stage('fixture_clearance', 'fixture_clearance.py', out / 'house.json')
        stage('read_photos', 'read_photos.py', ROOT, '--out', out, python=HERMES_PY)
        stage('read_site', 'read_site.py', '--out', out, '--parcel-id', 834380)
        report['validator'] = validation(stage('validate', 'validate.py', out, allowed=(0, 1)))
        tick = perf_counter()
        row = report['stages']['copy_editor_data'] = {}
        try:
            data = ROOT / 'app' / 'data'
            data.mkdir(exist_ok=True)
            for src in [*(out / name for name in ('house.json', 'facades.json', 'site.json')), HERE / 'build.js']:
                temp = data / f'.{src.name}.tmp'
                shutil.copyfile(src, temp)
                temp.replace(data / src.name)
        finally:
            row['seconds'] = round(perf_counter() - tick, 3)
            print(f"copy_editor_data: {row['seconds']:.3f}s", flush=True)
        stage('render', 'render_editor.py', out / 'renders')
        report['renders'] = [str((out / 'renders' / f'{name}.png').relative_to(ROOT)) for name in ('floor-0', 'floor-1', 'exterior-front', 'exterior-rear')]
        for path in report['renders']:
            if not (ROOT / path).stat().st_size:
                raise RuntimeError(f'Empty screenshot: {path}')
        report['status'] = 'validation_failed' if report['validator']['total']['FAIL'] else 'pass'
    except (RuntimeError, OSError) as exc:
        report['error'] = str(exc)
        print(exc, file=sys.stderr)
    finally:
        report['total_seconds'] = round(perf_counter() - start, 3)
        path = out / 'run_report.json'
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(report, indent=2) + '\n')
        temp.replace(path)
        if report['validator']:
            for key in ('checks', 'acceptance_counts', 'total'):
                print(f"{key}: {report['validator'][key]}")
        print(f"{report['status']}: {report['total_seconds']:.3f}s total; {path.relative_to(ROOT)}")
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
