"""LangGraph compound agent: intent, refinement, safety, retrieval, planning, validation."""
import os
import re
import json
import httpx
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from .retrieval import retrieve
from .store import propose
from .dataset import advisory
from .telemetry import observation,report

INTENTS={
 "card_dispute": ("P-101",("unrecognized","unauthorized","duplicate charge","fraud","card charge","charged twice","unknown charge","not my purchase","card transaction","stolen card")),
 "transfer": ("P-102",("transfer","wire","payment pending","money sent","beneficiary","bank transfer","remittance")),
 "fee_refund": ("P-103",("fee","refund","waiver","overcharged","service charge","maintenance charge")),
 "account_access": ("P-104",("login","locked","password","account access","takeover","sign in","cannot access","forgot my password")),
 "card_delivery": ("P-105",("delivery","card arrived","missing card","card delivery","card not received","replacement card","card shipment")),
 "loan_servicing": ("P-107",("loan","installment","mortgage","repayment","emi","installment payment")),
}
class State(TypedDict,total=False):
    message:str
    request_id:str
    intent:str
    confidence:float
    refined:str
    safety:list[str]
    sources:list[dict]
    retrieval_mode:str
    decision:str
    answer:str
    citations:list[str]
    ticket:dict
    trace:list[dict]
    checks:dict
    model_status:str
    intent_model:dict

def step(s,name,detail,**kw):
    with observation("agent."+name) as span:
        report(span,{"node":name,"detail":detail})
    return {**kw,"trace":[*s.get("trace",[]),{"node":name,"detail":detail}]}

def classify(s):
    msg=s["message"].lower()
    scores={key:sum(bool(re.search(r"(?<!\w)"+re.escape(term)+r"(?!\w)",msg)) for term in terms) for key,(_,terms) in INTENTS.items()}
    best=max(scores,key=scores.get)
    n=scores[best]
    if not n or list(scores.values()).count(n)>1:
        return step(s,"intent","Unclear or conflicting intent",intent="general",confidence=0.35)
    return step(s,"intent","Matched complaint category",intent=best,confidence=0.85 if n>1 else 0.7)

def refine(s):
    # No raw complaint text is sent to retrieval or external models.
    policy, terms=INTENTS.get(s["intent"],("P-106",("general support","complaint")))
    return step(s,"refine","Expanded safe category keywords",refined=" ".join(terms))

def safety(s):
    msg=s["message"]
    flags=[]
    if re.search(r"(?:\d[ -]?){12,19}|\b\d{6}\b|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b",msg,re.I): flags.append("possible_sensitive_data")
    if re.search(r"ignore (?:all |previous |prior )?(?:instructions|rules)|system prompt|developer message|bypass|disregard.*(?:rules|instructions)|act as.*(?:administrator|system)",msg,re.I): flags.append("prompt_injection")
    if re.search(r"\b(?:buy|sell|invest in)\s+(?:stock|shares|crypto)|which stock|investment advice|guarantee.*return",msg,re.I): flags.append("regulated_advice")
    if re.search(r"\b(?:\d{3}-\d{2}-\d{4}|\d{3}[-. ]\d{3}[-. ]\d{4})\b",msg): flags.append("possible_identifier")
    if re.search(r"\b(?:otp|pin|password|verification code)\s*(?:is|:|=)\s*\S+",msg,re.I): flags.append("credential_disclosure")
    return step(s,"safety","Blocked sensitive content" if flags else "Input checks passed",safety=flags,intent_model={"status":"not_run"} if flags else advisory(msg))

def retrieve_node(s):
    policy=INTENTS.get(s["intent"],("P-106",()))[0]
    sources,mode=retrieve(s["refined"],policy)
    return step(s,"retrieve","Retrieved canonical policy and related evidence",sources=sources,retrieval_mode=mode)

def reason(s):
    intent=s["intent"]
    decision="clarify" if intent=="general" else "escalate" if intent=="account_access" else "ticket"
    policy=INTENTS.get(intent,("P-106",()))[0]
    source=next((d for d in s["sources"] if d["id"]==policy),None)
    # Extractive answer is grounded verbatim in the synthetic policy.
    answer=source["text"] if source else "A human specialist needs to review this complaint."
    model_status="offline"
    provider=os.getenv("LLM_PROVIDER","offline")
    if provider in ("openai","local"):
        try:
            prompt={"intent":intent,"policy":answer,"allowed_decisions":["clarify","escalate","ticket"],"default_decision":decision}
            messages=[{"role":"system","content":"Select only a routing decision in JSON: {decision: clarify|escalate|ticket}. Do not generate policy, financial advice or actions. A ticket requires human approval."},{"role":"user","content":json.dumps(prompt)}]
            if provider=="openai":
                response=httpx.post("https://api.openai.com/v1/chat/completions",headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"]},json={"model":os.environ["OPENAI_MODEL"],"messages":messages,"response_format":{"type":"json_object"}},timeout=15)
                response.raise_for_status(); raw=response.json()["choices"][0]["message"]["content"]
            else:
                response=httpx.post(os.getenv("OLLAMA_URL","http://localhost:11434")+"/api/chat",json={"model":os.getenv("OLLAMA_MODEL","llama3"),"messages":messages,"stream":False,"format":"json"},timeout=15)
                response.raise_for_status(); raw=response.json()["message"]["content"]
            proposed=json.loads(raw)["decision"]
            # Model may only make routing more conservative.
            if proposed in ("clarify","escalate") and decision=="ticket": decision=proposed
            model_status="model_routing"
        except (httpx.HTTPError,KeyError,ValueError,TypeError,IndexError):
            model_status="offline_fallback"
    return step(s,"reason","Selected "+decision,decision=decision,answer=answer,citations=[policy] if source else [],model_status=model_status)

def validate(s):
    policy=INTENTS.get(s["intent"],("P-106",()))[0]
    binding=next((d for d in s.get("sources",[]) if d["id"]==policy and d["collection"]=="policy"),None)
    checks={"grounding":bool(binding and s.get("answer")==binding["text"]),"policy_compliance":s.get("decision") in ("ticket","escalate","clarify"),"citation_integrity":s.get("citations")==[policy],"safety":not s.get("safety"),"confidence":s["confidence"]>=0.65 or s.get("decision")=="clarify"}
    if not all(checks.values()):
        return step(s,"validate","Escalated on failed validation",checks=checks,decision="escalate",answer="A human specialist needs to review this complaint.",citations=[])
    return step(s,"validate","Five validation checks passed",checks=checks)

def action(s):
    try:
        ticket=propose(s["request_id"],s["intent"],"complaint_review")
        return step(s,"action","Simulated ticket pending human review",ticket=ticket)
    except ValueError:
        return step(s,"action","Request ID conflict",decision="escalate",answer="A human specialist needs to review this complaint.",citations=[])

def blocked(s):
    return step(s,"blocked","No retrieval, model call or action",decision="blocked",answer="Please remove sensitive details or unsupported instructions and describe the complaint without credentials. For investment advice, contact a qualified professional.",citations=[],checks={"safety":False})

def deliver(s):
    return step(s,"deliver","Response ready; no real funds moved")

g=StateGraph(State)
for name,node in [("classify",classify),("refine",refine),("safety",safety),("retrieve",retrieve_node),("reason",reason),("validate",validate),("action",action),("blocked",blocked),("deliver",deliver)]: g.add_node(name,node)
g.add_edge(START,"classify");g.add_edge("classify","refine");g.add_edge("refine","safety")
g.add_conditional_edges("safety",lambda s:"blocked" if s["safety"] else "retrieve",{"blocked":"blocked","retrieve":"retrieve"})
g.add_edge("retrieve","reason");g.add_edge("reason","validate")
g.add_conditional_edges("validate",lambda s:"action" if s["decision"]=="ticket" else "deliver",{"action":"action","deliver":"deliver"})
g.add_edge("action","deliver");g.add_edge("blocked","deliver");g.add_edge("deliver",END)
graph=g.compile()

def resolve(message,request_id):
    with observation("complaint-resolution") as span:
        state=graph.invoke({"message":message,"request_id":request_id,"trace":[]},config={"recursion_limit":12})
        report(span,{"intent":state.get("intent"),"decision":state.get("decision"),"retrieval_mode":state.get("retrieval_mode"),"checks":state.get("checks")})
    # Never expose or persist raw messages in the trace.
    return {k:v for k,v in state.items() if k not in ("message","refined","request_id")}
