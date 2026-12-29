# Data provenance and evaluation

## BANKING77

- Dataset: PolyAI BANKING77, CC BY 4.0, https://huggingface.co/datasets/PolyAI/banking77
- Revision: 8eed2b348ec07d40ffbe91dcc4718e2f0f977714
- Train: 10,003 rows; held-out test: 3,080 rows. See data/banking77_metrics.json for exact SHA-256 checksums, mapping, confusion matrix and metrics.
- A hashed multinomial naive Bayes model maps 77 original classes to six supported coarse categories. It is an advisory/shadow signal only. No loan categories exist in this dataset; loan servicing remains rule based.
- Attribution: Casanueva et al., "Efficient Intent Detection with Dual Sentence Encoders", 2020, https://arxiv.org/abs/2003.04807.
- The raw utterances are not distributed in the repository.

Reproduce:
```sh
curl -L 'https://huggingface.co/datasets/PolyAI/banking77/resolve/8eed2b348ec07d40ffbe91dcc4718e2f0f977714/data/train-00000-of-00001.parquet' -o /tmp/bank-train.parquet
curl -L 'https://huggingface.co/datasets/PolyAI/banking77/resolve/8eed2b348ec07d40ffbe91dcc4718e2f0f977714/data/test-00000-of-00001.parquet' -o /tmp/bank-test.parquet
python -m app.dataset /tmp/bank-train.parquet /tmp/bank-test.parquet
FLASHRANK_ENABLED=0 python -m app.ragas_eval --test /tmp/bank-test.parquet
FLASHRANK_ENABLED=1 python -m app.ragas_eval --test /tmp/bank-test.parquet
```

## CFPB

100 public rows from the analytics-ready CFPB mirror at https://huggingface.co/datasets/Bob-68/cfpb-consumer-complaints, via the dataset server first-rows endpoint. Original source: https://www.consumerfinance.gov/data-research/consumer-complaints/. Direct official API access did not complete. The sample is nonrepresentative and produces eight product/issue/response-category aggregates with at least three records per group. No raw narrative, company, location, exact date or complaint ID is retained. Historical responses are contextual, not regulatory guidance. Re-ingest an official downloaded CSV locally with `python -m app.cfpb_ingest /path/to/complaints.csv`; only the three specified categorical fields enter the aggregates.

## Held-out retrieval benchmark

RAGAS IDBasedContextPrecision and IDBasedContextRecall with 60 mapped BANKING77 test examples (12 per five represented non-general categories). This is blind retrieval with the deterministic policy lookup disabled. Only the mapped policy ID is marked relevant; case documents are treated as non-relevant under this narrow definition. Baseline hybrid recall@4 0.6333, MRR 0.3833, precision@4 0.1583. FlashRank recall@4 0.7167, MRR 0.5444, precision@4 0.1792. These are fixture-relative ranking metrics, not real regulatory accuracy.

FinanceBench has a non-commercial license and tests company financial document QA, not customer complaints; it is intentionally not embedded in this demo. SEC and FDIC are not necessary for complaint eligibility and are not represented as ingested.
