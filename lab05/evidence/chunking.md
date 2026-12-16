# Chunking experiment

Questions with a known source: **11** (from `tests/questions.md`). A *hit* means the expected document is among the top results. No language model is used here, only retrieval.

| Chunk size | Overlap | Chunks | Avg length (chars) | Hit@1 | Hit@3 | Missed at top 3 |
|---|---|---|---|---|---|---|
| 150 | 0 | 39 | 168 | 7/11 | 10/11 | #12 |
| 150 | 60 | 39 | 172 | 7/11 | 10/11 | #12 |
| 300 | 50 | 26 | 218 | 8/11 | 10/11 | #14 |
| 500 | 80 | 24 | 233 | 8/11 | 10/11 | #14 |
| 1200 | 0 | 24 | 233 | 8/11 | 10/11 | #14 |

## What I notice (write this yourself)

- Which setting retrieved best, and why do you think so?
- What went wrong with very small chunks? With very large chunks?
- Did overlap help? Show one question where it did or did not.
- Which setting did you choose for `ingest.py`, and why?
