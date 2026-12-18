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
    totals = re.findall(r'^\*\*(\d+) screens; (\d+) consensus blockers; (\d+) failed screens\.\*\*$', report, re.M)
    if (not report.startswith('# Consensus screen review\n')
            or re.findall(r'^Samples per screen: (.+)$', report, re.M) != ['3']
            or len(totals) != 1 or not screens
            or len({name for name, _ in screens}) != len(screens)):
        sys.exit('Ace release check: expected complete three-sample consensus evidence.')
    count, blockers, failed = map(int, totals[0])
    print(f'Ace final review: {count} screens, {blockers} consensus blockers, {failed} failed screens')
    # Singleton [BLOCKER] lines are retained for triage and are not votes to block.
    consensus_lines = any(re.search(r'^\s*[-*]?\s*\[BLOCKER\]', re.split(r'^### ', part, maxsplit=1, flags=re.M)[0], re.M | re.I)
                          for part in report.split('\n### Consensus blockers\n')[1:])
    if (count != len(screens) or blockers or failed or consensus_lines
            or any(verdict != 'NO CONSENSUS BLOCKER' for _, verdict in screens)):
        sys.exit('Ace release check: consensus blocked or incomplete.')


if __name__ == '__main__':
    main()
