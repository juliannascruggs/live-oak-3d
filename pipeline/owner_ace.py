"""Owner-only DesignEase queue. Output is data, not shell/tool calls."""
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
from uuid import UUID

SCENE = '900-w-live-oak-st'
TTL = 365 * 86400


def validate_plan(plan, context):
    if (type(plan) is not dict or set(plan) != {'op','id','label'} or
            plan['op'] != 'rename_object' or type(plan['id']) is not str or
            not plan['id'].startswith('object:') or
            plan['id'] not in {r['id'] for r in context['selection']} or
            type(plan['label']) is not str or not 1 <= len(plan['label'].strip()) <= 60 or
            any(ord(c) < 32 or ord(c) == 127 for c in plan['label'])):
        raise ValueError('Unsupported instruction')
    return {**plan, 'label': plan['label'].strip()}


def validate_context(c):
    if type(c) is not dict or set(c) != {'text','selection','nearby'}:
        raise ValueError('Invalid context')
    if type(c['text']) is not str or not 1 <= len(c['text'].strip()) <= 1000:
        raise ValueError('Invalid text')
    for k, limit in [('selection',12), ('nearby',32)]:
        if type(c[k]) is not list or len(c[k]) > limit:
            raise ValueError('Invalid selection')
        for row in c[k]:
            if (type(row) is not dict or type(row.get('id')) is not str or
                    not re.fullmatch(r'[A-Za-z0-9_:.@/ \-]{1,120}', row['id']) or
                    type(row.get('name')) is not str or len(row['name']) > 120):
                raise ValueError('Invalid target')
    return {'text':c['text'], 'selection':[{k:r[k] for k in ('id','name')} for r in c['selection']]}


class Queue:
    def __init__(self, path, signer, password):
        if len(signer) < 32 or not password:
            raise ValueError('Missing owner credentials')
        self.signer, self.password = signer, hashlib.sha256(password).digest()
        self.db = sqlite3.connect(path, timeout=5)
        self.db.executescript('''CREATE TABLE IF NOT EXISTS devices (id TEXT PRIMARY KEY, expires INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS attempts (at INTEGER, addr TEXT);
            CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, device TEXT NOT NULL, payload TEXT NOT NULL,
                created INTEGER NOT NULL, status TEXT NOT NULL, plan TEXT);''')

    def unlock(self, password, addr):
        now = int(time.time())
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.db.execute('DELETE FROM attempts WHERE at<=?', (now-600,))
            if self.db.execute('SELECT count(*) FROM attempts').fetchone()[0] >= 50 or self.db.execute(
                    'SELECT count(*) FROM attempts WHERE addr=?', (addr,)).fetchone()[0] >= 8:
                raise OverflowError
            self.db.execute('INSERT INTO attempts VALUES (?,?)', (now,addr))
        if not hmac.compare_digest(self.password, hashlib.sha256(password.encode()).digest()):
            raise PermissionError
        device, expires = secrets.token_hex(32), now+TTL
        with self.db:
            self.db.execute('INSERT INTO devices VALUES (?,?)', (device,expires))
        return f'{device}.{self.signature(device)}'

    def signature(self, device):
        return hmac.new(self.signer, device.encode(), hashlib.sha256).hexdigest()

    def verify(self, token):
        if not re.fullmatch(r'[a-f0-9]{64}\.[a-f0-9]{64}', token):
            raise PermissionError
        device, mac = token.split('.')
        if not hmac.compare_digest(self.signature(device),mac) or not self.db.execute(
                'SELECT 1 FROM devices WHERE id=? AND expires>?', (device,time.time())).fetchone():
            raise PermissionError
        return device

    def revoke(self, device):
        with self.db:
            self.db.execute('DELETE FROM devices WHERE id=?',(device,))
            self.db.execute("UPDATE jobs SET status='failed', plan=NULL WHERE device=? AND status IN ('queued','running','ready')", (device,))

    def submit(self, device, data):
        if (type(data) is not dict or set(data) != {'id','scene','context'} or data['scene'] != SCENE or
                type(data['id']) is not str or str(UUID(data['id'])) != data['id']):
            raise ValueError('Invalid request')
        context = validate_context(data['context'])
        if context['text'].lstrip().startswith('Test from DesignEase'):
            raise ValueError('Test instruction excluded')
        payload = json.dumps(context,sort_keys=True)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            old = self.db.execute('SELECT device,payload FROM jobs WHERE id=?',(data['id'],)).fetchone()
            if old:
                if old != (device,payload):
                    raise LookupError
            else:
                if self.db.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running') OR created>?", (time.time()-600,)).fetchone()[0]>=12:
                    raise OverflowError
                self.db.execute("INSERT INTO jobs VALUES (?,?,?,?,'queued',NULL)",(data['id'],device,payload,int(time.time())))
        return self.status(device,data['id'])

    def status(self, device, ident):
        row = self.db.execute('SELECT status,plan FROM jobs WHERE id=? AND device=?',(ident,device)).fetchone()
        if not row:
            raise LookupError
        return {'id':ident,'status':row[0], **({'plan':json.loads(row[1])} if row[0]=='ready' else {})}

    def ack(self, device, ident, success=True):
        self.status(device,ident)
        with self.db:
            self.db.execute("UPDATE jobs SET status=?,plan=NULL WHERE id=? AND device=? AND status='ready'",('done' if success else 'failed',ident,device))
        return self.status(device,ident)

    def cancel(self, device, ident):
        with self.db:
            self.db.execute("UPDATE jobs SET status='failed',plan=NULL WHERE id=? AND device=? AND status IN ('queued','running','ready')",(ident,device))

    def recover(self):
        with self.db:
            self.db.execute("UPDATE jobs SET status='failed' WHERE status='running'")

    def work(self, run):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if self.db.execute("SELECT 1 FROM jobs WHERE status='running'").fetchone():
                return False
            row = self.db.execute("""SELECT j.id,j.payload FROM jobs j JOIN devices d ON j.device=d.id
                WHERE j.status='queued' AND d.expires>? ORDER BY j.created,j.rowid LIMIT 1""",(time.time(),)).fetchone()
            if not row:
                return False
            self.db.execute("UPDATE jobs SET status='running' WHERE id=?",(row[0],))
        try:
            c = json.loads(row[1]); proposal = validate_plan(run(c),c)
            state, result = 'ready', json.dumps(proposal)
        except Exception:
            state, result = 'failed', None
        with self.db:
            self.db.execute("UPDATE jobs SET status=?,plan=? WHERE id=? AND status='running'",(state,result,row[0]))
        return True
