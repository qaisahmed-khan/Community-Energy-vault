import json
import hashlib
import sqlite3
from filelock import FileLock
from contextlib import contextmanager
from datetime import datetime, timezone
from .config import LOCAL

def now(): return datetime.now(timezone.utc).isoformat()
def decimalize(v):
    if type(v)==int: return str(v)
    if isinstance(v,(tuple,list)): return [decimalize(x) for x in v]
    if hasattr(v,'items'): return {k:decimalize(x) for k,x in v.items()}
    return v
def dumps(v):
    def default(x):
        if isinstance(x,bytes): return '0x'+x.hex()
        return dict(x)
    return json.dumps(v,sort_keys=True,separators=(',',':'),default=default)

class Store:
    def __init__(self):
        self.deployment_uuid=None
        self.path=LOCAL/'cev.sqlite3'
        with self.db() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS schema_version(version INTEGER PRIMARY KEY);
            INSERT OR IGNORE INTO schema_version VALUES(1);
            CREATE TABLE IF NOT EXISTS deployments(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tx_intents(id TEXT PRIMARY KEY,deployment TEXT,signer TEXT,method TEXT,args TEXT,nonce TEXT,hash TEXT,state TEXT,attempts INTEGER DEFAULT 0,error TEXT,receipt TEXT);
            CREATE TABLE IF NOT EXISTS chain_events(deployment TEXT,tx TEXT,logindex INTEGER,blocknumber INTEGER,blockhash TEXT,name TEXT,payload TEXT,PRIMARY KEY(deployment,tx,logindex));
            CREATE TABLE IF NOT EXISTS projections(deployment TEXT PRIMARY KEY,blocknumber INTEGER,blockhash TEXT,payload TEXT);
            CREATE TABLE IF NOT EXISTS meter_batches(deployment TEXT,scenario TEXT,period INTEGER,revision INTEGER,payload TEXT,PRIMARY KEY(deployment,scenario,period,revision));
            CREATE TABLE IF NOT EXISTS meter_hours(deployment TEXT,scenario TEXT,timestamp TEXT,household INTEGER,demand TEXT,useWh TEXT,PRIMARY KEY(deployment,scenario,timestamp,household));
            CREATE TABLE IF NOT EXISTS community_hours(deployment TEXT,scenario TEXT,timestamp TEXT,payload TEXT,PRIMARY KEY(deployment,scenario,timestamp));
            CREATE TABLE IF NOT EXISTS payment_attempts(id TEXT PRIMARY KEY,deployment TEXT,timestamp TEXT,payload TEXT);
            CREATE TABLE IF NOT EXISTS disputes(id TEXT PRIMARY KEY,deployment TEXT,payload TEXT);
            ''')
        with FileLock(str(LOCAL/'migration.lock'),timeout=60):
            with self.db() as c:
                version=c.execute('SELECT MAX(version) FROM schema_version').fetchone()[0]
                if version<2:
                    backups=LOCAL/'backups'; backups.mkdir(exist_ok=True)
                    dest=sqlite3.connect(backups/f'pre-v2-{datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")}.sqlite3')
                    c.backup(dest);dest.close()
                    c.execute('CREATE TABLE IF NOT EXISTS ui_requests(deployment TEXT,signer TEXT,control TEXT,intent TEXT,done INTEGER DEFAULT 0,PRIMARY KEY(deployment,signer,control))')
                    c.execute('INSERT OR IGNORE INTO schema_version VALUES(2)')
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=60)
        try:
            yield c; c.commit()
        except Exception:
            c.rollback(); raise
        finally: c.close()
    def key(self,id):
        if not self.deployment_uuid or id.startswith(self.deployment_uuid+'-'): return id
        # Retain recovery access to version-one IDs already in this deployment.
        with self.db() as c:
            row=c.execute('SELECT deployment FROM tx_intents WHERE id=?',(id,)).fetchone()
            if row and row[0]==self.deployment_uuid: return id
        return self.deployment_uuid+'-'+hashlib.sha256(id.encode()).hexdigest()
    def intent(self,id):
        id=self.key(id)
        with self.db() as c:
            c.row_factory=sqlite3.Row
            r=c.execute('SELECT * FROM tx_intents WHERE id=?',(id,)).fetchone()
            return dict(r) if r else None
    def update(self,id,**fields):
        id=self.key(id)
        allowed={'nonce','hash','state','attempts','error','receipt'}
        assert set(fields)<=allowed
        with self.db() as c:
            c.execute('UPDATE tx_intents SET '+','.join(f'{k}=?' for k in fields)+' WHERE id=?',(*fields.values(),id))
    def intents(self,deployment):
        with self.db() as c:
            c.row_factory=sqlite3.Row
            return [dict(r) for r in c.execute('SELECT id,signer,method,nonce,hash,state,attempts,error FROM tx_intents WHERE deployment=?',(deployment,))]
    def ui_request(self,deployment,signer,control):
        import uuid
        with self.db() as c:
            c.execute('INSERT OR IGNORE INTO ui_requests(deployment,signer,control,intent) VALUES(?,?,?,?)',(deployment,signer,control,str(uuid.uuid4())))
            return c.execute('SELECT intent,done FROM ui_requests WHERE deployment=? AND signer=? AND control=?',(deployment,signer,control)).fetchone()
    def ui_done(self,deployment,signer,control):
        with self.db() as c: c.execute('UPDATE ui_requests SET done=1 WHERE deployment=? AND signer=? AND control=?',(deployment,signer,control))
    def new_ui_requests(self,deployment,signer):
        with self.db() as c: c.execute('DELETE FROM ui_requests WHERE deployment=? AND signer=?',(deployment,signer))
