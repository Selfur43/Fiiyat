"""Persistent, explicitly approved column mappings (SQLite)."""
import sqlite3
import unicodedata
import re
from pathlib import Path
from datetime import datetime,timezone

ALLOWED={'code','material_no','name','supplier','qty','month','year','date',
         'price','eur','usd','try','currency','unit','eau','tool'}

def clean(s):
    s=str(s or '').casefold().replace('ı','i')
    s=''.join(c for c in unicodedata.normalize('NFKD',s) if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-z0-9]+',s))

class SchemaMemory:
    def __init__(self, db_path='schema_memory.sqlite3'):
        self.db_path=str(db_path)
        Path(self.db_path).parent.mkdir(parents=True,exist_ok=True)
        with self._connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS mappings (
                source_type TEXT NOT NULL, header TEXT NOT NULL,
                field TEXT NOT NULL, approved_by TEXT NOT NULL,
                approved_at TEXT NOT NULL,
                PRIMARY KEY(source_type,header))''')
    def _connect(self):
        db=sqlite3.connect(self.db_path,timeout=15)
        db.execute('PRAGMA busy_timeout=15000')
        return db
    def approve(self,header,field,approved_by,source_type=''):
        if field not in ALLOWED:raise ValueError('Unknown field')
        if not clean(header) or not str(approved_by).strip():raise ValueError('Header and approver required')
        with self._connect() as db:
            db.execute('''INSERT INTO mappings VALUES(?,?,?,?,?)
                ON CONFLICT(source_type,header) DO UPDATE SET
                field=excluded.field,approved_by=excluded.approved_by,
                approved_at=excluded.approved_at''',
                (clean(source_type),clean(header),field,str(approved_by),
                 datetime.now(timezone.utc).isoformat()))
    def lookup(self,header,source_type=''):
        with self._connect() as db:
            row=db.execute('SELECT field FROM mappings WHERE source_type=? AND header=?',
                           (clean(source_type),clean(header))).fetchone()
        return row[0] if row else None
    def list_approved(self):
        with self._connect() as db:
            return [dict(zip(('source_type','header','field','approved_by','approved_at'),r))
                    for r in db.execute('SELECT * FROM mappings ORDER BY source_type,header')]
    def revoke(self,header,source_type=''):
        with self._connect() as db:
            db.execute('DELETE FROM mappings WHERE source_type=? AND header=?',
                       (clean(source_type),clean(header)))
