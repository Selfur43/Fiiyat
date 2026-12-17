import sqlite3,hashlib

def connect(path):
 c=sqlite3.connect(path,timeout=30)
 c.execute('PRAGMA journal_mode=WAL')
 c.executescript('''CREATE TABLE IF NOT EXISTS masters(kind TEXT,alias TEXT,canonical TEXT,PRIMARY KEY(kind,alias));
 CREATE TABLE IF NOT EXISTS imports(hash TEXT PRIMARY KEY,filename TEXT,records INTEGER);
 CREATE TABLE IF NOT EXISTS quotes(id INTEGER PRIMARY KEY,hash TEXT,code TEXT,supplier TEXT,price TEXT,currency TEXT,sent_at TEXT,location TEXT,status TEXT);
 CREATE INDEX IF NOT EXISTS quotes_code ON quotes(code);''')
 return c

def add_master(c,kind,alias,canonical):
 if kind not in ('material','supplier') or not alias.strip() or not canonical.strip():raise ValueError('All fields required')
 with c:c.execute('INSERT INTO masters VALUES(?,?,?) ON CONFLICT(kind,alias) DO UPDATE SET canonical=excluded.canonical',(kind,alias.strip().upper(),canonical.strip().upper()))

def resolve(c,kind,value):
 row=c.execute('SELECT canonical FROM masters WHERE kind=? AND alias=?',(kind,str(value or '').strip().upper())).fetchone()
 return row[0] if row else None

def save_quotes(c,filename,blob,quotes):
 h=hashlib.sha256(blob).hexdigest()
 with c:
  if c.execute('SELECT 1 FROM imports WHERE hash=?',(h,)).fetchone():return False
  c.execute('INSERT INTO imports VALUES(?,?,?)',(h,filename,len(quotes)))
  c.executemany('INSERT INTO quotes(hash,code,supplier,price,currency,sent_at,location,status) VALUES(?,?,?,?,?,?,?,?)',[(h,q['code'],q['supplier'],q['price'],q['currency'],q['sent_at'],q['location'],'REVIEW_REQUIRED') for q in quotes])
 return True

def ensure_business(c):
 c.executescript('''CREATE TABLE IF NOT EXISTS base_imports(hash TEXT PRIMARY KEY, filename TEXT, count INTEGER);
 CREATE TABLE IF NOT EXISTS base_rows(id INTEGER PRIMARY KEY,hash TEXT,code TEXT,supplier TEXT,name TEXT,kind TEXT,year INTEGER,month INTEGER,quantity TEXT,price TEXT,currency TEXT,unit TEXT,source TEXT,sheet TEXT,cell TEXT,status TEXT);
 CREATE INDEX IF NOT EXISTS base_code_idx ON base_rows(code);''')

def save_base(c,filename,blob,rows):
 h=hashlib.sha256(blob).hexdigest()
 with c:
  if c.execute('SELECT 1 FROM base_imports WHERE hash=?',(h,)).fetchone():return False
  c.execute('INSERT INTO base_imports VALUES(?,?,?)',(h,filename,len(rows)))
  c.executemany('INSERT INTO base_rows(hash,code,supplier,name,kind,year,month,quantity,price,currency,unit,source,sheet,cell,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',[(h,r.get('code'),r.get('supplier'),r.get('name'),r.get('kind'),r.get('year'),r.get('month'),r.get('quantity'),r.get('price'),r.get('currency'),r.get('unit'),r.get('source'),r.get('sheet'),r.get('cell'),r.get('status')) for r in rows])
 return True
