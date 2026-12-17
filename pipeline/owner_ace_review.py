"""List unresolved owner Tell Ace requests for private DesignEase triage. No writes."""
import argparse
import json
from pathlib import Path
import sqlite3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', type=Path)
    args = parser.parse_args()
    with sqlite3.connect(args.database.resolve().as_uri() + '?mode=ro', uri=True) as db:
        for ident, created, payload, reason in db.execute('''
            SELECT id, created, payload, plan FROM jobs
            WHERE status='needs_review' AND NOT EXISTS (SELECT 1 FROM eval_jobs WHERE eval_jobs.id=jobs.id)
            ORDER BY created, rowid
        '''):
            print(json.dumps(dict(id=ident, created=created, reason=reason, context=json.loads(payload))))


if __name__ == '__main__':
    main()
