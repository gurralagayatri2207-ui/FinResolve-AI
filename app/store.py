"""SQLite-backed audit/ticket store. All connectors are simulated."""
import os
import sqlite3
import uuid
from datetime import datetime, timezone

def connect():
    conn=sqlite3.connect(os.getenv("DB_PATH","complaints.sqlite3"),timeout=5)
    conn.row_factory=sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS tickets (id TEXT PRIMARY KEY, request_id TEXT UNIQUE, intent TEXT NOT NULL, action TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, reviewed_at TEXT)")
    return conn

def propose(request_id,intent,action):
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO tickets VALUES (?,?,?,?,?,?,NULL)",(str(uuid.uuid4()),request_id,intent,action,"pending_review",datetime.now(timezone.utc).isoformat()))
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
    import json
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, request_id TEXT NOT NULL, channel TEXT NOT NULL, decision TEXT NOT NULL, intent TEXT NOT NULL, trace TEXT NOT NULL, elapsed_ms REAL NOT NULL, created_at TEXT NOT NULL)")
        db.execute("INSERT INTO audit(request_id,channel,decision,intent,trace,elapsed_ms,created_at) VALUES (?,?,?,?,?,?,?)",(request_id,channel,result["decision"],result["intent"],json.dumps(result["trace"]),elapsed_ms,datetime.now(timezone.utc).isoformat()))

def audit_summary():
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, request_id TEXT NOT NULL, channel TEXT NOT NULL, decision TEXT NOT NULL, intent TEXT NOT NULL, trace TEXT NOT NULL, elapsed_ms REAL NOT NULL, created_at TEXT NOT NULL)")
        counts={row[0]:row[1] for row in db.execute("SELECT decision, COUNT(*) FROM audit GROUP BY decision")}
        total=sum(counts.values())
        mean=db.execute("SELECT AVG(elapsed_ms) FROM audit").fetchone()[0]
        return {"processed":total,"decision_counts":counts,"mean_latency_ms":round(mean or 0,2)}
