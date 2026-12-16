# Lab 5: Beliefs and Memory: Retrieval (RAG)

**Topic:** Short-term state, long-term memory, retrieval over documents (RAG)

**Style:** Standalone, code

Instructions are in the DCIT 403 Laboratory Manual (version 2), Lab 5.

## Deliverables

- `ingest.py`, `rag_agent.py`, `concept_check.md`, `notes.md`, `memory.json`
- `tests/questions.md`, `evidence/results.md`, `evidence/chunking.md`

Put outputs, traces, logs and screenshots in `evidence/`. Answer `concept_check.md` before the Wednesday session. Steps marked Independent in the manual are done on your own between the Thursday and Wednesday labs.

## Run

```bash
python lab05/ingest.py
python lab05/rag_agent.py
python lab05/rag_agent.py --ask "What time does the lab close on Saturday?"
python lab05/rag_agent.py --eval
```

Normal chat and `--ask` output contain only the assistant response. Use `/trace` in chat or
`--trace` with `--ask` to show retrieval details explicitly.
