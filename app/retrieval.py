"""Hybrid retrieval: BM25 lexical rank + cosine vectors, fused with RRF.
Only trusted policy fixtures can authorize a response. External cases are
context, never instructions.
"""
import hashlib
import json
import math
import os
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

DATA=Path(__file__).resolve().parent.parent/"data"/"knowledge.json"
def documents():
    base=json.loads(DATA.read_text())
    extra=DATA.with_name("cfpb_cases.json")
    if extra.exists(): base.extend(json.loads(extra.read_text()))
    return base
def tokens(text):
    return re.findall(r"[a-z0-9]+",text.lower())
def embed(text, size=256):
    vector=[0.0]*size
    for word in tokens(text):
        h=int(hashlib.sha256(word.encode()).hexdigest(),16)
        vector[h%size]+=1
    norm=math.sqrt(sum(v*v for v in vector)) or 1
    return [v/norm for v in vector]

def bm25_rank(query, docs):
    words=[tokens(d["title"]+" "+d["text"]) for d in docs]
    avg=sum(map(len,words))/max(1,len(words)) or 1
    q=set(tokens(query))
    df={t:sum(t in w for w in words) for t in q}
    scores=[]
    for d,ws in zip(docs,words):
        counts=Counter(ws); score=0.0
        for t in q:
            f=counts[t]
            idf=math.log(1+(len(docs)-df[t]+.5)/(df[t]+.5))
            score+=idf*f*2.5/(f+1.5*(.25+.75*len(ws)/avg))
        scores.append((score,d["id"]))
    return [key for score,key in sorted(scores,key=lambda x:(-x[0],x[1]))]

def vector_rank(query, docs):
    q=embed(query)
    scores=[(sum(a*b for a,b in zip(q,embed(d["title"]+" "+d["text"]))),d["id"]) for d in docs]
    return [key for score,key in sorted(scores,key=lambda x:(-x[0],x[1]))]

def fuse(*rankings):
    scores={}
    for ranking in rankings:
        for rank,key in enumerate(dict.fromkeys(ranking),1):
            scores[key]=scores.get(key,0)+1/(60+rank)
    return sorted(scores,key=lambda k:(-scores[k],k))

def index(client):
    from qdrant_client import models
    for collection in ("policy","cases"):
        name="finai_"+collection
        if not client.collection_exists(name):
            client.create_collection(name, vectors_config=models.VectorParams(size=256,distance=models.Distance.COSINE))
        points=[models.PointStruct(id=int(d["id"].split("-")[1]),vector=embed(d["title"]+" "+d["text"]),payload=d) for d in documents() if d["collection"]==collection]
        client.upsert(name,points,wait=True)
    return client

def ingest_qdrant(url):
    from qdrant_client import QdrantClient
    return index(QdrantClient(url=url,timeout=10))

def qdrant_rank(client,query):
    hits=[p for col in ("policy","cases") for p in client.query_points("finai_"+col,query=embed(query),limit=5).points if p.payload]
    return [p.payload["id"] for p in sorted(hits,key=lambda p:-p.score)]

@lru_cache(maxsize=1)
def ranker():
    from flashrank import Ranker
    return Ranker(model_name="ms-marco-TinyBERT-L-2-v2",cache_dir=os.getenv("FLASHRANK_CACHE","/tmp/fin-flashrank"),max_length=256)

def neural_rerank(query,docs):
    from flashrank import RerankRequest
    ranked=ranker().rerank(RerankRequest(query=query,passages=[{"id":d["id"],"text":d["title"]+" "+d["text"]} for d in docs]))
    return [row["id"] for row in ranked]

def retrieve(query, policy_id, limit=4, client=None):
    docs=documents()
    trusted={d["id"]:d for d in docs}
    lexical=bm25_rank(query,docs)
    vectors=vector_rank(query,docs)
    mode="offline_hybrid"
    if client is not None or os.getenv("QDRANT_URL"):
        try:
            if client is None:
                from qdrant_client import QdrantClient
                client=QdrantClient(url=os.environ["QDRANT_URL"],timeout=3)
            vectors=qdrant_rank(client,query)
            mode="qdrant_hybrid"
        except Exception:
            mode="offline_hybrid_fallback"
    ranked=fuse(lexical,vectors)
    if os.getenv("FLASHRANK_ENABLED","0")=="1":
        try:
            ranked=neural_rerank(query,[trusted[k] for k in ranked[:20] if k in trusted])
            mode+="+flashrank"
        except Exception:
            mode+="+rerank_fallback"
    # Explicit policy-ID lookup is separate from contextual retrieval.
    policy=trusted.get(policy_id)
    selected=([policy] if policy else [])+[trusted[k] for k in ranked if k!=policy_id and k in trusted][:max(0,limit-(1 if policy else 0))]
    return selected,mode

if __name__=="__main__":
    ingest_qdrant(os.environ["QDRANT_URL"])
    print("Indexed policy and case collections")
