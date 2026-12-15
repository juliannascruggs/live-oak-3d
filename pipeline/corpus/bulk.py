#!/usr/bin/env python3
"""Bounded, resumable public AB+C intake from an existing City metadata snapshot."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

PIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPE))
from city_plans import address, run


def candidates(rows):
    seen = set()
    for row in sorted(rows, key=lambda r: (r.get('number_of_floors') == '2', r.get('applied_date', ''), r['folderrsn']), reverse=True):
        if (str(row.get('number_of_units')) != '1' or 'R- 101' not in row.get('sub_type', '')
                or not row.get('issued_date') or len(row['permit_number']) > 20):
            continue
        try:
            normalized = address(row['project_name'])
        except ValueError:
            continue
        if normalized != row['project_name'].strip().upper() or normalized in seen:
            continue
        seen.add(normalized)
        yield normalized, row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--city', type=Path, default=PIPE/'corpus/run/permits.json')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--limit', type=int, default=5, choices=range(1, 101), metavar='1..100')
    parser.add_argument('--archive-to-laptop', action='store_true', help='Mirror verified cases to private ~/AceCorpus on the MacBook')
    parser.add_argument('--skip-permit', action='append', default=[], help='Defer a specific unresolved case to manual review')
    args = parser.parse_args()
    os.umask(0o077)
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with (root/'.acquisition.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        collect(args, root)


def collect(args, root):
    log = root/'acquisition.jsonl'
    history = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    done = {r['folderrsn'] for r in history if r['status'] in ('plan_set', 'no_plan_attachment', 'unverified_sheets')}
    existing = {p.parents[1].name for p in (PIPE/'inputs').glob('*/city/report.json')}
    snapshot = json.loads(args.city.read_text())
    counts = Counter()
    search_misses = 0
    for normalized, row in candidates(snapshot['cases']):
        if sum(counts.values()) >= args.limit or shutil.disk_usage(root).free < 10 * 2**30:
            break
        slug = re.sub(r'[^a-z0-9]+', '-', normalized.lower()).strip('-')
        if slug in existing or row['folderrsn'] in done or row['permit_number'] in args.skip_permit:
            continue
        folder = root/slug/'city'
        folder.mkdir(parents=True, exist_ok=True)
        case = argparse.Namespace(address=normalized, permit=row['permit_number'], lookup_only=False,
                                  local_pdf=None, refresh=False, no_ocr=False, no_parse=True, snapshot_case=row)
        report = run(case, folder)
        # Record results before anything else, including a laptop outage.
        status = report['status']
        summary = dict(folderrsn=row['folderrsn'], permit=row['permit_number'], slug=slug,
                       at=datetime.now(timezone.utc).isoformat(), status=status, seconds=report['seconds'],
                       sha256=report.get('sha256'), pages=report.get('page_count'),
                       diagnostic=report.get('portal',{}).get('message') or report.get('error'))
        if args.archive_to_laptop and status == 'plan_set':
            host = Path.home()/'.hermes/bin/laptop-ssh'
            with subprocess.Popen(['tar','-C',str(root),'-cf','-',slug], stdout=subprocess.PIPE) as tar:
                mirrored = subprocess.run([str(host),'umask 077; mkdir -p ~/AceCorpus; tar -xf - -C ~/AceCorpus'], stdin=tar.stdout, timeout=120)
                summary['laptop_copy'] = mirrored.returncode == 0 and tar.wait() == 0
        with log.open('a') as stream:
            stream.write(json.dumps(summary)+'\n')
            stream.flush()
            os.fsync(stream.fileno())
        counts[status] += 1
        print(json.dumps(summary), flush=True)
        if status == 'portal_timeout' and report.get('portal', {}).get('phase') == 'search':
            # A case can be absent from the public index even when it is in Open Data.
            # Leave it unresolved; stop after three consecutive case search failures.
            search_misses += 1
            if search_misses < 3:
                time.sleep(12 * search_misses)
                continue
        elif status in ('plan_set', 'no_plan_attachment', 'unverified_sheets', 'no_plan_review'):
            search_misses = 0
            if sum(counts.values()) < args.limit:
                time.sleep(4)
            continue
        print('Stopped acquisition on unverified portal/transport state; prior cases preserved.', flush=True)
        break
    print(json.dumps(dict(counts)), flush=True)


if __name__ == '__main__':
    main()
