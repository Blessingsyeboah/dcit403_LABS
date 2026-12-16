# Lab 5 notes: design choices and what I observed

> The "Design" part says what the code does. The "Observed" parts are for you: fill them in from your own runs. Delete these instructions when you are done.

## 1. Design (what was built)

| Part | Choice | Why |
|---|---|---|
| Documents | 5 fictional clinic files in `docs/` | Given with the lab |
| Chunking | Split at `##` headings, then at sentence boundaries; at most 500 characters; 80 characters of overlap | Each section is one idea, so a chunk answers one kind of question |
| Chunk header | Every chunk starts with "Document title \| Section heading" | A bare line like "Monday to Friday: 7:00am to 5:00pm" does not say it is about the laboratory |
| Embeddings | Chroma's built-in model (no key needed) | Runs in the Codespace, no free quota used |
| Index | Chroma, cosine distance, saved in `db/` | Small and easy to rebuild with `ingest.py` |
| Retrieval | Top 4 chunks; chunks with distance above 0.75 are dropped | If nothing is close, the agent says it does not know instead of guessing |
| Short-term state | Last 3 question and answer pairs in memory (`Agent.history`) | Needed for follow-ups like "What about Sunday?" |
| Query rewrite | One model call that turns a follow-up into a stand-alone question | The index cannot see the conversation |
| Long-term memory | `memory.json` with a `facts` dictionary | Survives restarts; can be read with `/memory` and erased with `/forget` |
| What is NOT remembered | Medical conditions, phone or ID numbers, addresses | Privacy: a clinic assistant should not store sensitive details |
| Answering | Model told to use only the context, cite the source, stay under 70 words, never diagnose or prescribe | Grounding and safety |

## 2. Chunk size I chose (from `evidence/chunking.md`)

- Setting chosen: ____ characters, overlap ____
- Why (use the hit rates from your own experiment):

## 3. Observed: where retrieval worked and failed

- Question(s) where the right document was NOT retrieved, and why:
- The distance values I saw for good matches: ____ to ____; for questions with no answer: ____ to ____
- Did I change `RAG_MAX_DISTANCE` (default 0.75)? To what, and why?

## 4. Observed: where the model failed even with the right chunks

- (for example: ignored the word limit, invented a detail, forgot to cite the source)

## 5. Memory

- What did the agent save after test 13? (look at `memory.json` after a chat run)
- Did it use the saved fact in test 14? How can you tell?
- What could go wrong with long-term memory? (wrong facts saved, old facts never updated, privacy)

## 6. Limits of this agent

- The documents are fictional and small (five files), so these results may not hold for a real clinic.
- Only eight to fourteen test questions; a few more phrasings would give a better picture.
- Rewriting and fact extraction cost extra model calls on every turn.

## 7. AI use

- Add your row to `AI_USE_LOG.md` and copy it into the report.
