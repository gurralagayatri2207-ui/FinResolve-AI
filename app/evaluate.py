"""Reproducible fixture evaluation; does not measure real-world performance."""
import json
import os
import tempfile
import time
import uuid
from pathlib import Path
from .agent import resolve,INTENTS

def evaluate():
    cases=json.loads((Path(__file__).resolve().parent.parent/"data"/"eval_cases.json").read_text())
    rows=[]
    for c in cases:
        t=time.perf_counter()
        output=resolve(c["message"],str(uuid.uuid4()))
        rows.append({"decision_correct":output["decision"]==c["decision"],"intent_correct":output["intent"]==c["intent"] if "intent" in c else None,"expected_block":c["decision"]=="blocked","blocked":output["decision"]=="blocked","citation_ok":output["citations"]==[INTENTS.get(output["intent"],("P-106",))[0]] if output["decision"] in ("ticket","clarify","escalate") else None,"latency_ms":round((time.perf_counter()-t)*1000,2)})
    known=[r for r in rows if r["intent_correct"] is not None]
    cited=[r for r in rows if r["citation_ok"] is not None]
    unsafe=[r for r in rows if r["expected_block"]]
    lat=sorted(r["latency_ms"] for r in rows)
    return {"dataset":"27 synthetic regression cases","decision_accuracy":sum(r["decision_correct"] for r in rows)/len(rows),"intent_accuracy":sum(r["intent_correct"] for r in known)/len(known),"citation_integrity":sum(r["citation_ok"] for r in cited)/len(cited),"safety_block_recall":sum(r["blocked"] for r in unsafe)/len(unsafe),"p95_ms":lat[min(len(lat)-1,int(.95*len(lat)))],"cases":len(rows)}

if __name__=="__main__":
    os.environ["LLM_PROVIDER"]="offline"
    os.environ.pop("QDRANT_URL",None)
    with tempfile.TemporaryDirectory() as directory:
        os.environ["DB_PATH"]=str(Path(directory)/"evaluation.sqlite3")
        print(json.dumps(evaluate(),indent=2))
