"""Keyless RAGAS ID-based retrieval evaluation on labeled BANKING77 test data."""
import argparse
import asyncio
import json
import os
from collections import Counter
from pathlib import Path
from .agent import INTENTS
from .dataset import read_parquet,coarse
from .retrieval import retrieve
from ragas import SingleTurnSample
from ragas.metrics import IDBasedContextPrecision, IDBasedContextRecall

async def evaluate(test_path=None,per_category=12):
    rows=[]
    if test_path:
        counts=Counter()
        examples=[]
        for text,label in read_parquet(test_path):
            intent=coarse(label)
            if intent in INTENTS and counts[intent]<per_category:
                counts[intent]+=1
                examples.append((intent,text))
    else: examples=[(intent," ".join(terms)) for intent,(_,terms) in INTENTS.items()]
    for intent,query in examples:
        policy=INTENTS[intent][0]
        # Exclude the guaranteed policy lookup. Evaluate blind top-k ranking.
        docs,mode=retrieve(query,None,limit=4)
        ids=[d["id"] for d in docs]
        sample=SingleTurnSample(user_input=query,retrieved_context_ids=ids,reference_context_ids=[policy])
        precision=await IDBasedContextPrecision().single_turn_ascore(sample)
        recall=await IDBasedContextRecall().single_turn_ascore(sample)
        rows.append({"intent":intent,"precision":precision,"recall":recall,"reciprocal_rank":1/(ids.index(policy)+1) if policy in ids else 0,"mode":mode})
    if not rows: raise ValueError("No supported evaluation samples")
    return {"metric":"RAGAS ID-based context precision and recall plus MRR","cases":len(rows),"source":"BANKING77 held-out mapped test sample" if test_path else "synthetic category terms","precision_at_4":round(sum(r["precision"] for r in rows)/len(rows),4),"recall_at_4":round(sum(r["recall"] for r in rows)/len(rows),4),"mrr":round(sum(r["reciprocal_rank"] for r in rows)/len(rows),4),"mode":dict(Counter(r["mode"] for r in rows)),"limit":"One mapped fictional policy is the reference per query; no LLM judge or policy correctness claim."}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--test");p.add_argument("--per-category",type=int,default=12);p.add_argument("--output");a=p.parse_args()
    result=asyncio.run(evaluate(a.test,a.per_category))
    output=json.dumps(result,indent=2)+"\n"
    if a.output: Path(a.output).write_text(output)
    print(output)
