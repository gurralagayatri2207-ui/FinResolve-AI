"""Transactional SQLite/PostgreSQL storage for simulated actions and audit events."""
import os
import sqlite3
import uuid
import json
from contextlib import contextmanager
from datetime import datetime, timezone

class DB:
    def __init__(self,conn,postgres=False): self.conn,self.postgres=conn,postgres
    def execute(self,sql,params=()):
        return self.conn.execute(sql.replace("?", "%s") if self.postgres else sql,params)

@contextmanager
def connect():
    url=os.getenv("DATABASE_URL")
    if url:
        import psycopg
        from psycopg.rows import dict_row
        conn=psycopg.connect(url,row_factory=dict_row,connect_timeout=5)
    else:
        conn=sqlite3.connect(os.getenv("DB_PATH","complaints.sqlite3"),timeout=5)
        conn.row_factory=sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")
    db=DB(conn,bool(url))
    try:
        db.execute("CREATE TABLE IF NOT EXISTS tickets (id TEXT PRIMARY KEY, request_id TEXT UNIQUE, intent TEXT NOT NULL, action TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, reviewed_at TEXT)")
        identity="BIGSERIAL PRIMARY KEY" if url else "INTEGER PRIMARY KEY"
        db.execute(f"CREATE TABLE IF NOT EXISTS audit (id {identity}, request_id TEXT NOT NULL, channel TEXT NOT NULL, decision TEXT NOT NULL, intent TEXT NOT NULL, trace TEXT NOT NULL, elapsed_ms REAL NOT NULL, created_at TEXT NOT NULL)")
        db.execute("CREATE INDEX IF NOT EXISTS tickets_created_idx ON tickets(created_at)")
        db.execute("CREATE INDEX IF NOT EXISTS audit_decision_idx ON audit(decision)")
        yield db
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()

def propose(request_id,intent,action):
    with connect() as db:
        db.execute("INSERT INTO tickets(id,request_id,intent,action,status,created_at,reviewed_at) VALUES (?,?,?,?,?,?,NULL) ON CONFLICT(request_id) DO NOTHING",(str(uuid.uuid4()),request_id,intent,action,"pending_review",datetime.now(timezone.utc).isoformat()))
        row=db.execute("SELECT * FROM tickets WHERE request_id=?",(request_id,)).fetchone()
        if row["intent"]!=intent or row["action"]!=action:
            raise ValueError("Request ID already belongs to another complaint type")
        return dict(row)

def review(ticket_id, approved):
    status="approved_simulated" if approved else "rejected"
    with connect() as db:
        result=db.execute("UPDATE tickets SET status=?, reviewed_at=? WHERE id=? AND status='pending_review'",(status,datetime.now(timezone.utc).isoformat(),ticket_id))
        row=db.execute("SELECT * FROM tickets WHERE id=?",(ticket_id,)).fetchone()
        if not row: return None
        if result.rowcount!=1: raise ValueError("Ticket already reviewed")
        return dict(row)

def list_tickets(limit=50):
    with connect() as db:
        return [dict(row) for row in db.execute("SELECT * FROM tickets ORDER BY created_at DESC LIMIT ?",(min(100,max(1,limit)),))]

def record_audit(request_id,channel,result,elapsed_ms):
    with connect() as db:
        db.execute("INSERT INTO audit(request_id,channel,decision,intent,trace,elapsed_ms,created_at) VALUES (?,?,?,?,?,?,?)",(request_id,channel,result["decision"],result["intent"],json.dumps(result["trace"]),elapsed_ms,datetime.now(timezone.utc).isoformat()))

def audit_summary():
    with connect() as db:
        counts={row["decision"]:row["count"] for row in db.execute("SELECT decision, COUNT(*) AS count FROM audit GROUP BY decision")}
        mean=db.execute("SELECT AVG(elapsed_ms) AS average FROM audit").fetchone()["average"]
        return {"processed":sum(counts.values()),"decision_counts":counts,"mean_latency_ms":round(mean or 0,2)}

def ready():
    with connect() as db: db.execute("SELECT 1").fetchone()
