import os
import secrets
import time
from typing import Literal
from pathlib import Path
from uuid import UUID
from fastapi import FastAPI, HTTPException, Header
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .agent import resolve
from .store import review, list_tickets, record_audit, audit_summary

app=FastAPI(title="Fin AI Agent",version="1.0.0")
class Complaint(BaseModel):
    message:str=Field(min_length=3,max_length=2000)
    request_id:UUID
    channel:Literal["web","email","mobile","chat"]="web"
class Review(BaseModel):
    approved:bool

@app.get("/health")
def health(): return {"status":"ok","demo":True}
@app.post("/api/complaints")
def complaint(body:Complaint):
    start=time.perf_counter()
    result=resolve(body.message,str(body.request_id))
    record_audit(str(body.request_id),body.channel,result,(time.perf_counter()-start)*1000)
    return result
def require_reviewer(x_reviewer_token):
    expected=os.getenv("REVIEWER_TOKEN","")
    if not expected or not secrets.compare_digest(expected,x_reviewer_token):
        raise HTTPException(403,"Reviewer authorization required")

@app.get("/api/reviewer/tickets")
def reviewer_tickets(x_reviewer_token:str=Header(default="")):
    require_reviewer(x_reviewer_token)
    return list_tickets()

@app.get("/api/reviewer/metrics")
def reviewer_metrics(x_reviewer_token:str=Header(default="")):
    require_reviewer(x_reviewer_token)
    return audit_summary()

@app.post("/api/tickets/{ticket_id}/review")
def review_ticket(ticket_id:UUID,body:Review,x_reviewer_token:str=Header(default="")):
    require_reviewer(x_reviewer_token)
    try: result=review(str(ticket_id),body.approved)
    except ValueError as e: raise HTTPException(409,str(e)) from e
    if not result: raise HTTPException(404,"Ticket not found")
    return result

dist=Path(__file__).resolve().parent.parent/"frontend"/"dist"
if dist.exists(): app.mount("/",StaticFiles(directory=dist,html=True),name="ui")
