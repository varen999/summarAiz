import sqlite3, json
from app.config import DB_PATH

def connect():
    con=sqlite3.connect(DB_PATH); con.row_factory=sqlite3.Row; return con
def init_db():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, name TEXT, file_type TEXT, text TEXT, metadata TEXT, summary TEXT, notes TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
def save_document(doc_id,name,file_type,text,metadata):
    with connect() as c: c.execute("INSERT OR REPLACE INTO documents(id,name,file_type,text,metadata) VALUES(?,?,?,?,?)",(doc_id,name,file_type,text,json.dumps(metadata)))
def save_results(doc_id,summary,notes):
    with connect() as c: c.execute("UPDATE documents SET summary=?, notes=? WHERE id=?",(summary,json.dumps(notes),doc_id))
def get_document(doc_id):
    with connect() as c: row=c.execute("SELECT * FROM documents WHERE id=?",(doc_id,)).fetchone()
    return dict(row) if row else None
def history():
    with connect() as c: rows=c.execute("SELECT id,name,file_type,created_at,summary FROM documents ORDER BY created_at DESC LIMIT 100").fetchall()
    return [dict(r) for r in rows]
def delete_document(doc_id):
    with connect() as c: c.execute("DELETE FROM documents WHERE id=?",(doc_id,))
