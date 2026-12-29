import os
from pathlib import Path
import json
import pytest
from app.dataset import advisory,coarse
from app.cfpb_ingest import aggregate
from app.retrieval import retrieve
from app.security import allowed
from app.telemetry import observation
from fastapi.testclient import TestClient
from app.main import app

def test_real_data_manifest():
    path=Path(__file__).resolve().parent.parent/"data"
    m=json.loads((path/"banking77_metrics.json").read_text())
    assert m["train_rows"]==10003 and m["test_rows"]==3080
    assert m["original_labels"]==77 and m["accuracy"]>.6
    assert advisory("My bank transfer has not arrived")["status"]=="shadow"
    assert coarse("failed_transfer")=="transfer"

def test_cfpb_privacy():
    rows=[{"product":"Credit card","issue":"Billing dispute","company_response_to_consumer":"Closed with explanation","consumer_complaint_narrative":"PRIVATE NARRATIVE","company":"SECRET"}]*4
    n,docs=aggregate(rows)
    assert n==4 and len(docs)==1
    assert "PRIVATE" not in str(docs) and "SECRET" not in str(docs)
    assert aggregate(rows[:2])[1]==[]

def test_flashrank_integration(monkeypatch):
    if not Path(os.getenv("FLASHRANK_CACHE","/tmp/fin-flashrank"),"ms-marco-TinyBERT-L-2-v2").exists():
        pytest.skip("Preload FlashRank model for integration test")
    monkeypatch.setenv("FLASHRANK_ENABLED","1")
    docs,mode=retrieve("duplicate credit card charge","P-101")
    assert "+flashrank" in mode and docs[0]["id"]=="P-101"

def test_rate_limit(monkeypatch):
    monkeypatch.delenv("REDIS_URL",raising=False)
    assert allowed("unit-test",limit=1)
    assert not allowed("unit-test",limit=1)

def test_headers_and_ready(monkeypatch,tmp_path):
    monkeypatch.setenv("DB_PATH",str(tmp_path/"db.sqlite3"))
    monkeypatch.delenv("DATABASE_URL",raising=False)
    client=TestClient(app)
    r=client.get("/ready")
    assert r.status_code==200 and r.headers["X-Frame-Options"]=="DENY"
    assert client.post("/api/complaints",content="x"*17000).status_code==413

def test_tracing_disabled(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY",raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY",raising=False)
    with observation("unit") as span: assert span is None
