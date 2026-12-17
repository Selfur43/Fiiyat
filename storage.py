"""SQLite record storage with source-level replacement and audit provenance."""
import json,sqlite3

def connect(path='purchasing.sqlite'):
    conn=sqlite3.connect(path)
    conn.execute('CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY, source TEXT NOT NULL, sheet TEXT, location TEXT, kind TEXT, material_no TEXT, material_name TEXT, supplier TEXT, payload TEXT NOT NULL)')
    conn.execute('CREATE INDEX IF NOT EXISTS ix_material ON records(material_no)')
    return conn

def save_records(rows,source,path='purchasing.sqlite'):
    with connect(path) as conn:
        conn.execute('DELETE FROM records WHERE source=?',(source,))
        conn.executemany('INSERT INTO records(source,sheet,location,kind,material_no,material_name,supplier,payload) VALUES (?,?,?,?,?,?,?,?)',[
          (source,r.get('sheet',''),r.get('location',''),r.get('kind',''),r.get('material_no',''),r.get('material_name',''),r.get('supplier',''),json.dumps(r,ensure_ascii=False,default=str)) for r in rows])
    return len(rows)

def all_records(path='purchasing.sqlite'):
    with connect(path) as conn:return [json.loads(x[0]) for x in conn.execute('SELECT payload FROM records ORDER BY id')]
