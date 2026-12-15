"""Run the editor mesh shell check on a JSON manifest of {name: scene_dir}."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

CHECK = Path(__file__).with_name('check_shell.mjs').resolve()


def audit(item, output):
    name, scene = item
    pair = {}
    for mode, flags in [('before', ['--before']), ('after', [])]:
        result = subprocess.run(['node', str(CHECK), str(scene), *flags],
                                capture_output=True, text=True, timeout=300)
        report = json.loads(result.stdout)
        if result.returncode not in (0, 1):
            raise RuntimeError(f'{name}/{mode}: {result.stderr}')
        (output/mode/f'{name}.json').write_text(result.stdout)
        pair[mode] = {k: report.get(k) for k in ('status','cameras','rays','leaks','byLocation','envelope')}
    return name, pair


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path, help='Scene paths relative to current directory')
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    rows = json.loads(args.manifest.read_text())
    if not isinstance(rows, dict) or not rows or any(not k or Path(k).name != k or k in {'.','..'} for k in rows):
        parser.error('Manifest must contain simple, unique case names and scene paths')
    for mode in ('before', 'after'):
        (args.output/mode).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        summary = dict(pool.map(lambda item: audit(item, args.output), rows.items()))
    (args.output/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    for name, pair in summary.items():
        before, after = pair['before'], pair['after']
        print(f"{name}: {before['leaks']:,} -> {after['leaks']:,} / {after['rays']:,} rays ({after['status']})")
    return int(any(p['after']['status'] != 'pass' for p in summary.values()))


if __name__ == '__main__':
    raise SystemExit(main())
