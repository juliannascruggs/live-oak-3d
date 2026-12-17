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


FINISHES = 'oak white walnut concrete terrazzo marble steel plaster'.split()
TYPES = 'box chair furniture cabinet island lounge outdoor bench shelf hooks sink toilet dishwasher partition pendant'.split()

# Values are editor data only. No tool names, paths, or arbitrary properties.
NEEDS = ('scope', 'capability', 'layout')
FIELDS = {
    'restore_position': {},
    'correct_room': {'action':['open','merge','label'],'label':'optional-label'},
    'rename_object': {'label':'label'}, 'move':{'delta_in':'vector'},
    'rotate':{'deg':(-360,360)}, 'resize':dict.fromkeys(('w','d','h'),(1,600)),
    'delete':{}, 'duplicate':{'offset':'horizontal'},
    'add_object':{'type':TYPES,'offset':'horizontal','w':(1,240),'d':(1,240),'h':(1,144),'label':'label','color':'color'},
    'place':{'type':TYPES,'at':'point','w':(1,240),'d':(1,240),'h':(1,144),'lift':(0,110),'label':'label','color':'color'},
    'set_finish':{'finish':FINISHES}, 'paint':{'color':'color'},
    'fit_run_to_wall':{}, 'counter_flush':{'overhang_in':(0,6)},
    'cabinet_depth':{'depth_in':(8,48)},
    'add_opening':{'kind':['door','window','opening'],'w':(18,72),'h':(18,94),'sill':(0,72),'offset_in':(-240,240)},
}


def number(v, lo, hi):
    return type(v) in (int,float) and lo <= v <= hi


def vector(v, n, lo, hi):
    return type(v) is list and len(v)==n and all(number(x,lo,hi) for x in v)


def field(v, rule):
    if isinstance(rule,tuple): return number(v,*rule)
    if isinstance(rule,list): return type(v) is str and v in rule
    if rule in ('vector','horizontal'): return vector(v,3,-600,600) and (rule!='horizontal' or v[1]==0)
    if rule=='point': return vector(v,2,-10000,10000)
    if rule=='color': return type(v) is str and bool(re.fullmatch(r'#[a-fA-F0-9]{6}',v))
    if rule=='optional-label' and v=='': return True
    return type(v) is str and 1<=len(v.strip())<=60 and all(ord(c)>=32 and ord(c)!=127 for c in v)


def validate_plan(plan, context):
    legacy=type(plan) is dict and plan.get('op')=='rename_object'
    if legacy: plan={'ops':[plan]}
    if type(plan) is not dict or set(plan)!={'ops'} or type(plan['ops']) is not list or not 1<=len(plan['ops'])<=8:
        raise ValueError('Unsupported instruction')
    selected={r['id'] for r in context['selection']}
    ids=selected|{r['id'] for r in context.get('nearby',[])}
    area=context.get('area')
    if area: ids.add('area')
    out=[]
    for op in plan['ops']:
        if type(op) is not dict or type(op.get('op')) is not str: raise ValueError('Invalid operation')
        kind=op['op']; rules=FIELDS.get(kind)
        # The instant protocol spells a custom paint as set_finish/color.
        if kind=='set_finish' and 'color' in op: rules=FIELDS['paint']
        if rules is None or set(op)!={'op','id',*rules} or type(op['id']) is not str or op['id'] not in ids or not all(field(op[k],r) for k,r in rules.items()):
            raise ValueError('Invalid operation')
        if (kind in ('place','correct_room')) != (op['id']=='area') or (area and kind not in ('place','add_opening','correct_room')):
            raise ValueError('Invalid area operation')
        if kind=='correct_room' and (len(plan['ops'])!=1 or (op['action']=='label' and not op['label'].strip()) or (op['action']!='label' and op['label'] not in (('', 'closet') if op['action']=='open' else ('',)))):
            raise ValueError('Invalid room correction')
        if kind=='restore_position' and (len(plan['ops'])!=1 or op['id']!='0:cabinet:island' or op['id'] not in selected):
            raise ValueError('Invalid original-position target')
        if kind=='place':
            x,z=op['at']; p=area['polygon']
            if not (min(a[0] for a in p)<=x<=max(a[0] for a in p) and min(a[1] for a in p)<=z<=max(a[1] for a in p)):
                raise ValueError('Outside the painted area')
        if kind=='rename_object' and (op['id'] not in selected or not op['id'].startswith('object:')):
            raise ValueError('Invalid label target')
        if kind=='add_opening' and op['id'] not in selected: raise ValueError('Select the wall first')
        out.append({**op, **({'label':op['label'].strip()} if 'label' in op else {})})
    return out[0] if legacy else {'ops':out}


def validate_context(c):
    if type(c) is not dict or not {'text','selection','nearby'}<=set(c) or set(c)-{'text','selection','nearby','axes','area'}:
        raise ValueError('Invalid context')
    if type(c['text']) is not str or not 1 <= len(c['text'].strip()) <= 1000:
        raise ValueError('Invalid text')
    ids=set()
    for k, limit in [('selection',12), ('nearby',32)]:
        if type(c[k]) is not list or len(c[k]) > limit: raise ValueError('Invalid selection')
        for row in c[k]:
            if (type(row) is not dict or set(row)-{'id','name','kind','bbox','dims','finish','level','wall','editable'} or
                    type(row.get('id')) is not str or row['id'] in ids or
                    not re.fullmatch(r'[A-Za-z0-9_:.@/ \-]{1,120}', row['id']) or
                    type(row.get('name')) is not str or not 1<=len(row['name'])<=120 or
                    type(row.get('kind','')) is not str or len(row.get('kind',''))>48 or
                    type(row.get('finish','')) is not str or len(row.get('finish',''))>80 or
                    ('bbox' in row and (not vector(row['bbox'],6,-10000,10000) or any(a>b for a,b in zip(row['bbox'][:3],row['bbox'][3:])))) or
                    ('dims' in row and not vector(row['dims'],3,0,240000)) or
                    ('level' in row and (type(row['level']) is not int or not 0<=row['level']<100)) or
                    ('editable' in row and type(row['editable']) is not bool) or
                    ('wall' in row and not vector(row['wall'],3,0,240000))):
                raise ValueError('Invalid target')
            ids.add(row['id'])
    if 'axes' in c and (type(c['axes']) is not dict or set(c['axes'])!={'right','forward','east','north'} or not all(vector(v,2,-1.001,1.001) for v in c['axes'].values())):
        raise ValueError('Invalid axes')
    if 'area' in c:
        a=c['area']
        if (type(a) is not dict or not {'level','polygon'}<=set(a) or set(a)-{'level','polygon','rooms','anchor','obstacles'} or
                type(a['level']) is not int or not 0<=a['level']<100 or type(a['polygon']) is not list or
                not 3<=len(a['polygon'])<=160 or not all(vector(p,2,-10000,10000) for p in a['polygon']) or
                ('anchor' in a and not vector(a['anchor'],2,-10000,10000)) or
                type(a.get('rooms',[])) is not list or len(a.get('rooms',[]))>12 or
                any(type(r) is not str or len(r)>100 for r in a.get('rooms',[])) or
                type(a.get('obstacles',[])) is not list or len(a.get('obstacles',[]))>40 or
                not all(vector(b,4,-10000,10000) for b in a.get('obstacles',[]))):
            raise ValueError('Invalid painted area')
    return c


class Queue:
    def __init__(self, path, signer, password):
        if len(signer) < 32 or not password:
            raise ValueError('Missing owner credentials')
        self.signer, self.password = signer, hashlib.sha256(password).digest()
        self.db = sqlite3.connect(path, timeout=5)
        self.db.executescript('''CREATE TABLE IF NOT EXISTS devices (id TEXT PRIMARY KEY, expires INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS attempts (at INTEGER, addr TEXT);
            CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, device TEXT NOT NULL, payload TEXT NOT NULL,
                created INTEGER NOT NULL, status TEXT NOT NULL, plan TEXT);
            CREATE TABLE IF NOT EXISTS eval_jobs (id TEXT PRIMARY KEY);''')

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

    def submit(self, device, data, lane="owner"):
        if lane not in ("owner","eval"): raise ValueError("Invalid lane")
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
                if old != (device,payload) or bool(self.db.execute("SELECT 1 FROM eval_jobs WHERE id=?",(data['id'],)).fetchone()) != (lane=="eval"):
                    raise LookupError
            else:
                if (self.db.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running') AND (id IN (SELECT id FROM eval_jobs))=?",(lane=="eval",)).fetchone()[0]>=8 or
                    self.db.execute("SELECT count(*) FROM jobs WHERE device=? AND created>?",(device,time.time()-600)).fetchone()[0]>=36):
                    raise OverflowError
                self.db.execute("INSERT INTO jobs VALUES (?,?,?,?,'queued',NULL)",(data['id'],device,payload,int(time.time())))
                if lane=="eval": self.db.execute("INSERT INTO eval_jobs VALUES (?)",(data['id'],))
        return self.status(device,data['id'])

    def status(self, device, ident):
        row = self.db.execute('SELECT status,plan FROM jobs WHERE id=? AND device=?',(ident,device)).fetchone()
        if not row:
            raise LookupError
        return {'id':ident,'status':row[0], **({'plan':json.loads(row[1])} if row[0]=='ready' else {'reason':row[1]} if row[0]=='needs_review' else {})}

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

    def work(self, run, lane='owner'):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if lane=='eval' and self.db.execute("SELECT 1 FROM jobs WHERE status IN ('queued','running') AND id NOT IN (SELECT id FROM eval_jobs)").fetchone():
                return False
            row = self.db.execute("""SELECT j.id,j.payload FROM jobs j JOIN devices d ON j.device=d.id
                WHERE j.status='queued' AND d.expires>? AND (j.id IN (SELECT id FROM eval_jobs))=?
                ORDER BY j.created,j.rowid LIMIT 1""",(time.time(),lane=='eval')).fetchone()
            if not row:
                return False
            self.db.execute("UPDATE jobs SET status='running' WHERE id=?",(row[0],))
        try:
            c = json.loads(row[1]); proposal = run(c)
            if proposal == {}:
                state, result = 'needs_review', 'capability'
            elif type(proposal) is dict and set(proposal)=={'needs'} and proposal['needs'] in NEEDS:
                state, result = 'needs_review', proposal['needs']
            else:
                state, result = 'ready', json.dumps(validate_plan(proposal,c))
        except Exception:
            state, result = 'failed', None
        with self.db:
            self.db.execute("UPDATE jobs SET status=?,plan=? WHERE id=? AND status='running'",(state,result,row[0]))
        return True
