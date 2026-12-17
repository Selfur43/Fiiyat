"""SQLite persistence and non-destructive migration for legacy imports."""
import sqlite3,hashlib,json

def connect(path):
 c=sqlite3.connect(path,timeout=30,check_same_thread=False)
 c.execute('PRAGMA busy_timeout=30000')
 return c

def ensure_business(c):
 c.executescript('''CREATE TABLE IF NOT EXISTS base_imports(hash TEXT PRIMARY KEY,filename TEXT,count INTEGER);
 CREATE TABLE IF NOT EXISTS base_rows(id INTEGER PRIMARY KEY,hash TEXT,code TEXT,supplier TEXT,name TEXT,kind TEXT,year INTEGER,month INTEGER,quantity TEXT,price TEXT,currency TEXT,unit TEXT,source TEXT,sheet TEXT,cell TEXT,status TEXT);
 CREATE TABLE IF NOT EXISTS imports(hash TEXT PRIMARY KEY,filename TEXT,count INTEGER);
 CREATE TABLE IF NOT EXISTS quotes(id INTEGER PRIMARY KEY,hash TEXT,code TEXT,supplier TEXT,price TEXT,currency TEXT,sent_at TEXT,location TEXT,status TEXT);
 CREATE TABLE IF NOT EXISTS row_extras(base_id INTEGER PRIMARY KEY,material_no TEXT,material_code TEXT,material_name TEXT,material_class TEXT,price_date TEXT,metadata TEXT);
 CREATE TABLE IF NOT EXISTS supplier_aliases(alias TEXT PRIMARY KEY,canonical TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS verified_links(code TEXT PRIMARY KEY,material_name TEXT NOT NULL,approved_by TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS fx_rates(rate_date TEXT PRIMARY KEY,usd_to_eur TEXT NOT NULL);
 CREATE INDEX IF NOT EXISTS base_code_idx ON base_rows(code);
 ''')
 c.commit()

def save_base(c,filename,blob,rows):
 h=hashlib.sha256(blob).hexdigest()
 with c:
  if c.execute('SELECT 1 FROM base_imports WHERE hash=?',(h,)).fetchone():return False
  c.execute('INSERT INTO base_imports VALUES(?,?,?)',(h,filename,len(rows)))
  for r in rows:
   cur=c.execute('''INSERT INTO base_rows(hash,code,supplier,name,kind,year,month,quantity,price,currency,unit,source,sheet,cell,status)
   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',tuple([h]+[r.get(k) for k in ('code','supplier','name','kind','year','month','quantity','price','currency','unit','source','sheet','cell','status')]))
   c.execute('INSERT INTO row_extras VALUES(?,?,?,?,?,?,?)',(cur.lastrowid,r.get('material_no'),r.get('alternate_code'),r.get('name'),r.get('material_class'),r.get('price_date'),json.dumps(r.get('source_fields',{}),ensure_ascii=False)))
 return True

def save_quotes(c,filename,blob,quotes):
 h=hashlib.sha256(blob).hexdigest()
 with c:
  if c.execute('SELECT 1 FROM imports WHERE hash=?',(h,)).fetchone():return False
  c.execute('INSERT INTO imports VALUES(?,?,?)',(h,filename,len(quotes)))
  for q in quotes:
   c.execute('INSERT INTO quotes(hash,code,supplier,price,currency,sent_at,location,status) VALUES(?,?,?,?,?,?,?,?)',
    (h,q.get('code'),q.get('supplier'),q.get('price'),q.get('currency'),q.get('sent_at'),q.get('location'),'REVIEW_REQUIRED'))
 return True
