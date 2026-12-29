# FinResolve AI

An original compound-AI banking complaint resolution prototype for an engineering portfolio. It combines a bounded LangGraph workflow with policy-grounded retrieval, safety gates, auditable decisions, and human approval. **No real payment, refund, bank account modification, or CRM integration occurs.** All bundled knowledge is fictional, and confidence scores are heuristic.

## Architecture

```mermaid
flowchart TD
  UI[React complaint desk] --> API[FastAPI]
  API --> I[Intent classifier]
  I --> Q[Safe query refinement]
  Q --> S{Safety guardrails}
  S -->|blocked| B[Safe response]
  S -->|passed| R[Policy + case retrieval]
  R --> L[Constrained routing agent]
  L --> V{Five validation checks}
  V -->|grounded ticket| T[SQLite idempotent ticket]
  T --> H[Authorized human review]
  V -->|clarify or escalate| D[Response]
  B --> D
  T --> D
  H --> M[Simulated outcome only]
```

| Layer | Implementation |
|---|---|
| Application | React + TypeScript, complaint desk, reviewer queue, evidence and agent trace |
| Orchestration | LangGraph conditional routing with bounded execution |
| Retrieval | Two Qdrant collections, deterministic 256-dimensional hashed token vectors, BM25 and reciprocal-rank fusion; local hybrid fallback |
| Model | Offline routing by default; optional OpenAI-compatible OpenAI API or local Ollama routing |
| Actions | SQLite-backed mock ticket creation, idempotency key, token-gated approval and reviewer dashboard |
| Validation | Exact policy grounding, citation integrity, allowed decision, input safety and heuristic confidence |
| Observability | Structured node trace, sanitized SQLite audit log, reviewer metrics and offline benchmark |

The optional LLM can choose a more conservative route; it cannot generate account actions or override validation. Only sanitized intent and fictional policy text reach it. The complete complaint is not stored by the ticket connector. Input filtering is heuristic, not a privacy guarantee.

## Quick start

Requires Python 3.11+ and Node.js 20+.

```bash
git clone https://github.com/gurralagayatri2207-ui/FinResolve-AI.git
cd FinResolve-AI
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --reload --port 8000
# Another terminal:
cd frontend
npm install
npm run dev
```

Windows: activate using `.venv\Scripts\activate`. Open http://localhost:5173. API documentation: http://localhost:8000/docs.
Offline mode requires no API key and uses fictional authorization policies plus non-identifying real aggregate CFPB context. Enable FlashRank with FLASHRANK_ENABLED=1. The model is downloaded once on first use (or preloaded in Docker).

### Docker / Qdrant

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD to a URL-safe random secret, and optionally REVIEWER_TOKEN.
docker compose up --build -d
docker compose exec api python -m app.retrieval
```

Visit http://localhost:8000. Qdrant is optional; unavailability returns a labeled lexical fallback. Qdrant is not published to the host.

### Optional model

For local development set environment variables in the shell before starting Uvicorn. Docker Compose reads `.env`.

- `LLM_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_MODEL`: optional paid API request.
- `LLM_PROVIDER=local`, `OLLAMA_URL`, `OLLAMA_MODEL`: Ollama running separately.
- `REVIEWER_TOKEN`: strong secret needed to approve simulated tickets.
- `QDRANT_URL`: set to the vector store URL and run `python -m app.retrieval` to index fixtures.

## Example workflow

Input: “I was charged twice for a purchase.”

1. Detect card dispute.
2. Refine the query using safe category keywords.
3. Reject sensitive information and injection attempts.
4. Retrieve P-101 and related synthetic complaint cases.
5. Return an exact policy excerpt and propose a review ticket.
6. Validate policy grounding and citation integrity before creating an idempotent ticket.
7. An authenticated reviewer may approve/reject the simulated ticket.

```bash
curl -X POST http://localhost:8000/api/complaints \
  -H 'Content-Type: application/json' \
  -d '{"message":"I was charged twice","request_id":"5ab95c9c-cf4c-43be-a620-116a8dd32308"}'
```

Open the Reviewer queue tab, enter the server-side reviewer token, and approve or reject a simulated ticket. The API also accepts a channel label (web, email, mobile, chat); these are channel metadata, not live integrations. Review a returned ticket ID with `POST /api/tickets/{ticket_id}/review`, JSON `{"approved":true}` and the configured `X-Reviewer-Token` header. Never expose the token in client code.

## Data and evaluation

**Version 2 — real datasets and enhanced RAG.** The following supersedes the initial prototype scope.

Versioned corpus: seven fictional authorization policies, three synthetic examples, eight aggregated CFPB context documents derived from 100 public sample records, and a BANKING77 advisory intent model trained on 10,003 examples and tested on 3,080 separate examples. The original 77 labels are mapped to six categories. No raw consumer narratives, complaint IDs, company names, ZIP codes or personal information are committed. See [data provenance](docs/data.md).

```bash
python -m pytest tests -q
python -m app.evaluate
cd frontend && npm run build
```

Version 2 local verification: **29 tests passed**, including embedded Qdrant integration, and the React production build succeeded. The 27 authored synthetic regression cases achieved 27/27 correct routing decisions, correct intent for all 21 labeled cases, correct citation binding for all 21 non-blocked cases and 6/6 safety blocks. These results are not evidence of real-world generalization.

Tests cover six recognized intents, ambiguous queries, PII-like input, prompt injection, financial-advice requests, source tampering, request replay, reviewer authorization and approval state transitions.

## Project layout

```
app/             LangGraph, retrieval, ticket store, FastAPI
data/            Fictional policies and complaint cases
frontend/        React + TypeScript complaint workspace
tests/           API, safety, routing and idempotency tests
Dockerfile       Multi-stage frontend/backend container
docker-compose.yml  Qdrant + application with persistent volumes
```

## Production-readiness boundary

This is a functional portfolio prototype, not a regulated banking production product. A real deployment would require identity and role management, tenant isolation, redaction with measured recall, approved policy sources, real connectors with transactional reconciliation, encryption, audit retention, threat modeling, load testing and legal/compliance review. FlashRank neural reranking is integrated and tested; Langfuse is opt-in and requires a configured project; RAGAS runs genuine ID-based evaluation without paid LLM calls; PostgreSQL/Redis Compose services and adapters are provided (external service paths not yet live-tested). Learned semantic embeddings, live omnichannel connectors, and full CFPB ingestion remain future work. External model and container paths require environment-specific validation.

## Design notes

See [architecture and threat model](docs/design.md) and [evaluation](docs/evaluation.md). GitHub Actions runs backend tests, the regression benchmark and frontend compilation.

## V2 evidence and observability

- BANKING77 held-out accuracy **78.93%**, macro F1 **0.7123** (advisory only).
- RAGAS blind top-4 on 60 held-out queries: hybrid recall 0.6333, FlashRank recall 0.7167; MRR 0.3833 to 0.5444. Canonical policy pinning is disabled for this benchmark.
- Set LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY and LANGFUSE_BASE_URL to enable sanitized traces. No complaint text, IDs, credentials or raw context are exported. A live Langfuse dashboard needs credentials; no external provider calls were claimed.
- Optional DATABASE_URL and REDIS_URL support shared storage and rate limiting. Local SQLite is transactional and suitable for a single-instance demonstration.
- Run python -m app.ragas_eval for a keyless RAGAS fixture evaluation. For reproducible held-out tests see docs/data.md.
- Railway config uses a Docker build, dynamic PORT and storage /ready check. Public hosting is a portfolio demo, not live financial operations.
