"""Private Live Oak snapshots. Revision checks and retention are transactional."""
import json

MAX_DESIGN = 8 * 1024 * 1024
MAX_REQUEST = 10 * 1024 * 1024  # JSON string envelope; raw design has its own limit.


def checked(raw):
    if not isinstance(raw, str) or not 0 < len(raw.encode('utf-8')) <= MAX_DESIGN:
        raise ValueError('Invalid design size')
    try:
        data = json.loads(raw, parse_constant=lambda _: None)
    except RecursionError as exc:
        raise ValueError('Invalid design') from exc
    if (type(data) is not dict or type(data.get('version')) is not int or data['version'] != 1
            or not isinstance(data.get('objects'), list) or len(data['objects']) > 250
            or not isinstance(data.get('finishes'), dict)):
        raise ValueError('Invalid design')
    return raw


class StudioDesign:
    def __init__(self, db):
        self.db = db
        db.execute('''CREATE TABLE IF NOT EXISTS studio_designs (
            slot TEXT NOT NULL, rev INTEGER NOT NULL, raw TEXT NOT NULL, device TEXT NOT NULL,
            saved_at INTEGER NOT NULL DEFAULT (unixepoch()), PRIMARY KEY(slot,rev))''')

    def load(self, slot):
        row = self.db.execute('SELECT rev,raw FROM studio_designs WHERE slot=? AND rev>0 ORDER BY rev DESC LIMIT 1', (slot,)).fetchone()
        return dict(zip(('rev','design'), row or (0, None)))

    def save(self, slot, base, raw, device):
        if type(base) is not int or not 0 <= base < 2**53-1:
            raise ValueError('Invalid revision')
        checked(raw)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.load(slot)
            if row['design'] == raw:
                return {'rev': row['rev']}
            if row['rev'] != base:
                return {'rev': row['rev'], 'conflict': True}
            rev = base + 1
            self.db.execute('INSERT INTO studio_designs(slot,rev,raw,device) VALUES (?,?,?,?)', (slot,rev,raw,device))
            self.db.execute('DELETE FROM studio_designs WHERE slot=? AND rev>0 AND rev<=? AND device!=?', (slot, rev-50, 'recovery'))
            return {'rev': rev}

    def seed(self, raw):
        checked(raw)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.db.execute("SELECT rev FROM studio_designs WHERE slot='owner' AND raw=? ORDER BY rev DESC LIMIT 1", (raw,)).fetchone()
            if row:
                return row[0]
            # Recovery is a single pinned revision; a newer live save always stays current.
            rev = 0 if self.load('owner')['rev'] else 1
            self.db.execute("INSERT OR IGNORE INTO studio_designs(slot,rev,raw,device) VALUES ('owner',?,?,'recovery')", (rev,raw))
            return rev
