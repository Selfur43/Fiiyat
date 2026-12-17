"""Persist manually approved header mappings, never silently learn from uncertain rows."""
import json, sqlite3
from semantic_mapper import norm

def _db(path):
    conn=sqlite3.connect(path)
    conn.execute('CREATE TABLE IF NOT EXISTS approved_headers (header TEXT PRIMARY KEY, field TEXT NOT NULL)')
    return conn

def approve(header,field,path='schema_memory.sqlite'):
    from semantic_mapper import ALIASES
    if field not in ALIASES: raise ValueError('Unknown field')
    with _db(path) as conn:
        conn.execute('INSERT OR REPLACE INTO approved_headers VALUES (?,?)',(norm(header),field))

def approved(path='schema_memory.sqlite'):
    with _db(path) as conn:
        return dict(conn.execute('SELECT header,field FROM approved_headers'))
