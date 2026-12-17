"""Opt-in preflight for Ace's own DesignEase publish. Never deploys."""
import hashlib
import os
from pathlib import Path
import re
import sys


def main():
    source = os.environ.get('ACE_RELEASE_REVIEW')
    if not source:
        return
    try:
        report = Path(source).read_text()
    except OSError as exc:
        sys.exit(f'Ace publish stopped: cannot read the final review: {exc}')
    digest = hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()
    if re.findall(r'^Reviewed artifact SHA-256: ([a-f0-9]{64})$', report, re.M) != [digest]:
        sys.exit('Ace publish stopped: review does not match the staged page.')
    screens = re.findall(r'^## (.+?) — (.+)$', report, re.M)
    blockers = re.findall(r'^[ \t]*(?:[-*][ \t]+)?\[BLOCKER\]', report, re.M | re.I)
    completed = re.findall(r'^\*\*(\d+)/(\d+) screens without blockers; \d+ MAJOR items to fix or justify\.\*\*$', report, re.M)
    print(f'Ace final review: {len(blockers)} blockers / {len(screens)} screens')
    if blockers or not screens or len({name for name, _ in screens}) != len(screens) or any(
        not re.fullmatch(r'CLEAN|MINOR|MAJOR x[1-9]\d*', verdict) for _, verdict in screens
    ) or not completed or sum(int(passed) for passed, _ in completed) != len(screens) or sum(int(total) for _, total in completed) != len(screens):
        sys.exit('Ace publish stopped: final review has findings or incomplete evidence.')


if __name__ == '__main__':
    main()
