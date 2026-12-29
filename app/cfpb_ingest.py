"""Ingest CFPB categorical-only aggregates; raw descriptions are never retained."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parent.parent/"data"
SOURCE="https://huggingface.co/datasets/Bob-68/cfpb-consumer-complaints"
ORIGINAL="https://www.consumerfinance.gov/data-research/consumer-complaints/"
def clean(value):
    return value.strip() if isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9 ,()/&'’.-]{1,180}",value.strip()) else None
def aggregate(rows,min_count=3):
    counts=Counter()
    total=0
    for row in rows:
        total+=1
        p=clean(row.get("product") or row.get("Product"))
        i=clean(row.get("issue") or row.get("Issue"))
        r=clean(row.get("company_response_to_consumer") or row.get("Company response to consumer"))
        if p and i and r: counts[(p,i,r)]+=1
    docs=[]
    for n,((p,i,r),count) in enumerate(sorted(counts.items()),301):
        if count<min_count: continue
        docs.append({"id":f"C-{n}","collection":"cases","title":f"CFPB sample: {p} / {i}","text":f"In the sampled public CFPB records, {count} complaints in this product and issue category had the company response category '{r}'. These are historical reports, not bank policy or an entitlement.","source":ORIGINAL,"count":count,"kind":"aggregate"})
    return total,docs

def ingest(path,output=ROOT,min_count=3):
    path=Path(path)
    if path.suffix==".csv":
        with path.open(encoding="utf-8-sig",newline="") as f: total,docs=aggregate(csv.DictReader(f),min_count)
        source=ORIGINAL
    else:
        payload=json.loads(path.read_text())
        data=[r["row"] for r in payload["rows"]]
        total,docs=aggregate(data,min_count)
        source=SOURCE
    output.mkdir(parents=True,exist_ok=True)
    (output/"cfpb_cases.json").write_text(json.dumps(docs,indent=2)+"\n")
    manifest={"source":source,"original_source":ORIGINAL,"rows_processed":total,"aggregate_documents":len(docs),"minimum_group_size":min_count,"input_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"retained_fields":["product","issue","company_response_to_consumer"],"limitation":"Bounded convenience sample, not representative. No raw narratives, company names, IDs, ZIP codes or dates retained."}
    (output/"cfpb_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("path");args=p.parse_args();ingest(args.path)
