"""
Lab 05, Part 2: a RAG agent for the Asempa Community Clinic.

Per turn:
  1. Short-term state: keep the last few messages of the conversation.
  2. Rewrite the user's message into a standalone question
     ("What about Sunday?" -> "What are the clinic's opening hours on Sunday?").
  3. Retrieve the top-k chunks from Chroma.
  4. Answer ONLY from those chunks, cite the source file, or say "I don't know".
  5. Long-term memory: remember stated facts (e.g. "I have NHIS") in memory.json.

Run it:
    python lab05/rag_agent.py                  # interactive chat
    python lab05/rag_agent.py --ask "When does the lab open on Saturday?"
    python lab05/rag_agent.py --test           # runs tests/questions.md -> evidence/results.md
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from litellm import completion

sys.path.insert(0, str(Path(__file__).parent))
from ingest import COLLECTION, DB_DIR  # noqa: E402

load_dotenv()
MODEL = os.getenv("LLM_MODEL")

HERE = Path(__file__).parent
MEMORY_FILE = HERE / "memory.json"
TESTS = HERE / "tests" / "questions.md"
RESULTS = HERE / "evidence" / "results.md"

TOP_K = 4
MAX_DISTANCE = 1.5   # chunks further away than this are treated as "not relevant"
HISTORY_TURNS = 4    # short-term memory: last 4 user/assistant pairs

ANSWER_PROMPT = """You are the assistant for Asempa Community Clinic (a fictional clinic).
Answer the question using ONLY the numbered context passages below.

Rules:
- If the passages do not contain the answer, reply exactly: "I don't have that information in the clinic documents." Do not guess.
- Never invent times, prices or services.
- After each fact, cite the source file in square brackets, e.g. [opening_hours.md].
- Keep the answer short and plain.
- If the user's profile below is relevant (e.g. they have NHIS), use it.
"""

REWRITE_PROMPT = """Rewrite the user's last message as ONE standalone question that can be understood
without the conversation. Replace pronouns and fill in missing details (days, services,
places) using the conversation. If it is already standalone, return it unchanged.
Return only the question."""

FACT_PROMPT = """From the user's message, extract any lasting personal fact worth remembering for
later (e.g. "has active NHIS", "is a parent of a child under 12", "is pregnant").
Return JSON: {"facts": ["..."]}. If there is none, return {"facts": []}. JSON only."""


# ---------------------------------------------------------------
# Long-term memory (memory.json)
# ---------------------------------------------------------------
def load_memory() -> dict:
    if MEMORY_FILE.exists():
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    return {"facts": []}


def save_memory(mem: dict):
    MEMORY_FILE.write_text(json.dumps(mem, indent=2), encoding="utf-8")


def remember(user_message: str, mem: dict):
    raw = chat([{"role": "system", "content": FACT_PROMPT},
                {"role": "user", "content": user_message}])
    try:
        facts = json.loads(re.search(r"\{.*\}", raw, re.DOTALL).group(0))["facts"]
    except Exception:  # noqa: BLE001
        facts = []
    for f in facts:
        if f and f not in mem["facts"]:
            mem["facts"].append(f)
    if facts:
        save_memory(mem)


# ---------------------------------------------------------------
# Model, rewrite, retrieve, answer
# ---------------------------------------------------------------
def chat(messages) -> str:
    resp = completion(model=MODEL, messages=messages, temperature=0)
    return resp.choices[0].message.content.strip()


def rewrite(question: str, history: list) -> str:
    if not history:
        return question
    convo = "\n".join(f"{m['role']}: {m['content']}" for m in history[-2 * HISTORY_TURNS:])
    return chat([{"role": "system", "content": REWRITE_PROMPT},
                 {"role": "user", "content": f"Conversation:\n{convo}\n\nLast message: {question}"}])


def get_collection():
    import chromadb
    return chromadb.PersistentClient(path=str(DB_DIR)).get_collection(COLLECTION)


def retrieve(query: str, k: int = TOP_K):
    res = get_collection().query(query_texts=[query], n_results=k)
    hits = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append({"text": doc, "source": meta["source"], "section": meta["section"], "distance": dist})
    return hits


def answer(question: str, history: list, mem: dict):
    standalone = rewrite(question, history)
    hits = [h for h in retrieve(standalone) if h["distance"] <= MAX_DISTANCE]
    if not hits:
        return "I don't have that information in the clinic documents.", standalone, []
    context = "\n\n".join(f"[{i+1}] ({h['source']}) {h['text']}" for i, h in enumerate(hits))
    profile = "; ".join(mem["facts"]) or "nothing known"
    reply = chat([
        {"role": "system", "content": ANSWER_PROMPT},
        {"role": "user", "content": f"User profile: {profile}\n\nContext passages:\n{context}\n\nQuestion: {standalone}"},
    ])
    return reply, standalone, hits


# ---------------------------------------------------------------
# Test runner and chat loop
# ---------------------------------------------------------------
def run_tests():
    """tests/questions.md format: one question per line starting with '- ';
    a blank line starts a new conversation (so follow-ups share history)."""
    text = TESTS.read_text(encoding="utf-8")
    convos = [[l[2:].strip() for l in block.splitlines() if l.startswith("- ")]
              for block in re.split(r"\n\s*\n", text)]
    out = ["# Lab 5 results\n", f"Model: `{MODEL}`, top-k {TOP_K}\n"]
    for convo in filter(None, convos):
        history, mem = [], {"facts": []}
        out.append("\n---\n")
        for q in convo:
            reply, standalone, hits = answer(q, history, mem)
            history += [{"role": "user", "content": q}, {"role": "assistant", "content": reply}]
            out.append(f"**Q:** {q}\n\n- Rewritten: {standalone}\n"
                       f"- Retrieved: {', '.join(f'{h['source']} ({h['distance']:.2f})' for h in hits) or 'nothing'}\n"
                       f"- **Answer:** {reply}\n- Verdict (fill in): correct / wrong / refused correctly\n")
            print(f"Q: {q}\nA: {reply}\n")
    RESULTS.write_text("\n".join(out), encoding="utf-8")
    print(f"Saved {RESULTS}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ask")
    ap.add_argument("--test", action="store_true")
    args = ap.parse_args()

    if args.test:
        return run_tests()
    mem, history = load_memory(), []
    if args.ask:
        print(answer(args.ask, history, mem)[0])
        return
    print("Asempa Clinic assistant. Type 'quit' to stop.")
    while True:
        q = input("\nYou: ").strip()
        if q.lower() in {"quit", "exit", ""}:
            break
        reply, standalone, hits = answer(q, history, mem)
        print(f"  (searched: {standalone})")
        print(f"Bot: {reply}")
        history += [{"role": "user", "content": q}, {"role": "assistant", "content": reply}]
        remember(q, mem)


if __name__ == "__main__":
    main()
