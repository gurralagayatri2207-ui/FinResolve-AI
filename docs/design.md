# Architecture and design decisions

## Trust boundaries
- All input is untrusted. Regex checks screen common injection, PII and investment advice phrases. Raw complaints remain transient and are not passed to the external model or persisted in tickets or audit records.
- The trusted knowledge catalog consists of original fictional policies. A canonical policy ID is tied to a deterministic intent. BM25 and vector retrieval rank supporting documents independently; neither a case nor an LLM may authorize an action.
- LLM routing is optional and constrained: only a move toward clarification or escalation is accepted. It cannot create a payment or override a policy.
- The evidence validator checks the complete response against the policy excerpt and requires citation integrity before the action node.
- Tickets have unique request IDs. The reviewer must present an environment-configured secret; updates are atomic and only pending requests can transition.
- The HTTP audit log stores decisions, timing and structured agent events, not customer messages.
- The application is meant for localhost demonstration. Production requires real authentication, CSRF protection appropriate to credential choice, rate limits, tenant isolation, secret rotation, log retention, resilience, and authorized policies.

## Known trade-offs
Hashed token vectors are deterministic and cheap but are not learned semantic embeddings. A small lexical intent classifier is interpretable and auditable but brittle on novel language; no calibrated probability is claimed. Policy matching is exact rather than semantic entailment. The chosen design favors verifiable behavior and no paid dependency over general conversational fluency.

## Extension path
1. Introduce a versioned, approved policy ingestion pipeline with document provenance and review.
2. Train and benchmark intent models on licensed, privacy-reviewed datasets with frozen test sets.
3. Replace lexical vectors with a validated embedding model and assess cross-encoder reranking using recall@k and MRR.
4. Implement institution-specific ticket connectors, identity, isolation, monitoring and approval workflows.
5. Evaluate safety, fairness, latency and operational success with a human-labeled external test set before any live deployment.
