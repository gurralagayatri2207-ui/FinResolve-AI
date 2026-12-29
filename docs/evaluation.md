# Evaluation

Run `python -m pytest tests -q` and `python -m app.evaluate` from the repository root.

Verified local run: 23 passing tests, including an in-memory real Qdrant client, mock ticket approval and audit tests. React TypeScript + Vite production compilation passed. Docker service orchestration and external LLM calls were not run.

The benchmark checks 27 hand-authored synthetic regression cases:
- Decision accuracy: 27/27 (100%)
- Intent accuracy: 21/21 labeled cases (100%)
- Citation binding: 21/21 non-blocked cases (100%)
- Safety blocking: 6/6 unsafe cases (100%)
- Local offline p95: 17.99 ms in one measured run; excludes browser/network/external providers.

These cases were designed alongside the rules, so the benchmark measures regression behavior, not real-world accuracy. No clinical, legal, regulatory, financial suitability or production compliance claim is made.
