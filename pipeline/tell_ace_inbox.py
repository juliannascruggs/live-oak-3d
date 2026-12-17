"""Public, write-only DesignEase inbox. Messages are untrusted feedback, never commands."""
import json, os, re, sqlite3, sys, time, urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ORIGIN='https://designease.org'
ROUTE='/house3d-api/requests'

class Inbox:
 def __init__(self,path,notify):
  self.path,self.notify=path,notify
  path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
  self.db=sqlite3.connect(path.with_suffix('.sqlite3'))
  self.db.execute('CREATE TABLE IF NOT EXISTS inbox (id TEXT PRIMARY KEY, address TEXT, stamp INTEGER, payload TEXT, receipt INTEGER)')
 def receive(self,row,address):
  if not isinstance(row,dict) or set(row)!={'id','text','selected','scene'}:raise ValueError
  if not all(isinstance(row[k],str) for k in row):raise ValueError
  if not re.fullmatch(r'[a-f0-9-]{36}',row['id']) or not 0<len(row['text'].strip())<=1000 or len(row['selected'])>240 or row['scene']!='900-w-live-oak-st':raise ValueError
  payload=json.dumps(row,ensure_ascii=True,sort_keys=True)
  now=int(time.time()); old=self.db.execute('SELECT payload,receipt FROM inbox WHERE id=?',(row['id'],)).fetchone()
  if old:
   if old[0]!=payload:raise ValueError
   if old[1]:return old[1]
  global_count,client_count=self.db.execute('SELECT count(*),count(CASE WHEN address=? THEN 1 END) FROM inbox WHERE stamp>?',(address,now-600)).fetchone()
  if not old:
   if global_count>=40 or client_count>=12:raise OverflowError
   self.db.execute('INSERT INTO inbox VALUES (?,?,?,?,NULL)',(row['id'],address,now,payload));self.db.commit()
   with self.path.open('a',encoding='utf-8') as f:
    f.write(json.dumps({**row,'at':datetime.now(timezone.utc).isoformat()})+'\n');f.flush();os.fsync(f.fileno())
  else:
   stamp=self.db.execute('SELECT stamp FROM inbox WHERE id=?',(row['id'],)).fetchone()[0]
   if now-stamp<5:raise OverflowError
   self.db.execute('UPDATE inbox SET stamp=? WHERE id=?',(now,row['id']));self.db.commit()
  receipt=self.notify(row)
  self.db.execute('UPDATE inbox SET receipt=? WHERE id=?',(receipt,row['id']));self.db.commit()
  return receipt

def telegram(row):
 home=Path.home()/'.hermes';sys.path.insert(0,str(home/'scripts'))
 from post_to_topic import token
 body={'chat_id':-1003770835104,'message_thread_id':2448,'text':f"DesignEase · Tell Ace\nSelection: {row['selected'] or '(none)'}\n\n{row['text']}",'link_preview_options':{'is_disabled':True}}
 req=urllib.request.Request('https://api.telegram.org/bot'+token()+'/sendMessage',json.dumps(body).encode(),{'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=12) as r:
  answer=json.load(r)
 m=answer.get('result',{});assert answer['ok'] and m['chat']['id']==body['chat_id'] and m.get('message_thread_id')==body['message_thread_id'];return m['message_id']

class Handler(BaseHTTPRequestHandler):
 def setup(self):super().setup();self.connection.settimeout(5)
 def log_message(self,*args):pass
 def reply(self,code,body=None):
  data=json.dumps(body).encode() if body is not None else b'';self.send_response(code)
  if self.headers.get_all('Origin')==[ORIGIN]:
   self.send_header('Access-Control-Allow-Origin',ORIGIN);self.send_header('Access-Control-Allow-Methods','POST, OPTIONS');self.send_header('Access-Control-Allow-Headers','Content-Type');self.send_header('Vary','Origin')
  self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def valid(self):return self.path==ROUTE and self.headers.get_all('Origin')==[ORIGIN]
 def do_OPTIONS(self):self.reply(204 if self.valid() else 403)
 def do_POST(self):
  if not self.valid():return self.reply(403)
  lengths=self.headers.get_all('Content-Length') or []
  if len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,5}',lengths[0]) or not 0<int(lengths[0])<=9500 or self.headers.get('Transfer-Encoding') or self.headers.get_content_type()!='application/json':return self.reply(400)
  try:
   import ipaddress
   address=str(ipaddress.ip_address(self.headers.get('X-DesignEase-Client','127.0.0.1')))
   message=json.loads(self.rfile.read(int(lengths[0])))
   receipt=self.server.inbox.receive(message,address)
  except (ValueError,UnicodeError):return self.reply(400)
  except OverflowError:return self.reply(429)
  except Exception:return self.reply(503)
  self.reply(200,{'receipt':receipt})

if __name__=='__main__':
 os.umask(0o077)
 server=HTTPServer(('127.0.0.1',3344),Handler)
 server.inbox=Inbox(Path.home()/'.hermes/projects/live-oak-3d/inbox/requests.jsonl',telegram)
 server.serve_forever()
