"""
Lab 5, part 2: a clinic assistant with SHORT-TERM state, LONG-TERM memory and RETRIEVAL (RAG).

How one turn works
  1. REWRITE   "What about Sunday?" is turned into a stand-alone question using the
               recent conversation, because the search index cannot see the history.
  2. RETRIEVE  find the clinic-document chunks closest in meaning to that question.
               If nothing is close enough, the agent says it does not know (no guessing).
  3. ANSWER    the model must answer ONLY from the retrieved text and name its source.
  4. REMEMBER  if the user states a lasting fact ("my name is Kwame"), save it in memory.json.

The three kinds of "belief" in this lab
  - Short-term state : self.history (the last few turns, lost when you restart)
  - Long-term memory : memory.json (survives restarts, can be shown and erased)
  - Retrieved documents : the clinic documents in lab05/docs (the source of clinic facts)

Run it from the ROOT of your repository (build the index first: python lab05/ingest.py):
    python lab05/rag_agent.py                    # chat in the terminal
    python lab05/rag_agent.py --ask "What time does the lab close on Saturday?"
    python lab05/rag_agent.py --eval             # run tests/questions.md -> evidence/results.md

Chat commands:  /memory  show saved facts   /forget  erase memory   /reset  forget this chat   /trace  toggle retrieval details   /quit
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
import ingest  # noqa: E402

load_dotenv()
MODEL = os.getenv("LLM_MODEL")

HERE = Path(__file__).parent
MEMORY_FILE = HERE / "memory.json"
EVIDENCE = HERE / "evidence"

TOP_K = 4                                              # chunks passed to the model
MAX_DISTANCE = float(os.getenv("RAG_MAX_DISTANCE", "0.75"))   # cosine distance; larger = less similar
HISTORY_TURNS = 3                                      # how many recent question/answer pairs to remember
NOT_FOUND_REPLY = ("I don't have that information in the clinic documents. "
                   "Please contact the clinic reception.")


# ---------------------------------------------------------------
# Talking to the model (stays under the free-tier token limit)
# ---------------------------------------------------------------
TPM_LIMIT = int(os.getenv("TPM_LIMIT", "6500"))
_TOKEN_LOG = []


def _wait_for_budget(estimate):
    while True:
        now = time.time()
        _TOKEN_LOG[:] = [(t, n) for t, n in _TOKEN_LOG if now - t < 60]
        if not _TOKEN_LOG or sum(n for _, n in _TOKEN_LOG) + estimate <= TPM_LIMIT:
            return
        wait = max(60 - (now - _TOKEN_LOG[0][0]) + 0.5, 1)
        print(f"  (pausing {wait:.0f}s to stay under the token limit)")
        time.sleep(wait)


def llm(system, user, temperature=0.1):
    import litellm
    from litellm import completion

    litellm.suppress_debug_info = True
    litellm.drop_params = True
    if not MODEL:
        raise RuntimeError("LLM_MODEL is not set. Copy .env.example to .env.")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    estimate = (len(system) + len(user)) // 3 + 700
    for attempt in range(8):
        _wait_for_budget(estimate)
        try:
            resp = completion(model=MODEL, messages=messages, temperature=temperature,
                              reasoning_effort="low")
            used = getattr(getattr(resp, "usage", None), "total_tokens", None) or estimate
            _TOKEN_LOG.append((time.time(), used))
            return (resp.choices[0].message.content or "").strip()
        except Exception as e:
            if attempt == 7:
                raise
            m = re.search(r"try again in ([\d.]+)(ms|s)", str(e))
            wait = (float(m.group(1)) / (1000 if m.group(2) == "ms" else 1) + 2) if m else 10 * (attempt + 1)
            wait = min(max(wait, 3), 60)
            _TOKEN_LOG.append((time.time(), estimate))
            print(f"  (waiting {wait:.0f}s, try {attempt + 2} of 8)")
            time.sleep(wait)


def parse_json(text, default):
    m = re.search(r"(\{.*\}|\[.*\])", text, re.DOTALL)
    if not m:
        return default
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return default


# ---------------------------------------------------------------
# Long-term memory (memory.json)
# ---------------------------------------------------------------
def load_memory(path=MEMORY_FILE):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(data.get("facts"), dict):
            return data
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return {"facts": {}, "updated": None}


def save_memory(mem, path=MEMORY_FILE):
    mem["updated"] = date.today().isoformat()
    Path(path).write_text(json.dumps(mem, indent=2, ensure_ascii=False), encoding="utf-8")


# Only try to extract facts when the message sounds like the user is telling us about themselves.
SELF_TALK = re.compile(r"\b(my name is|i am|i'm|i have|i prefer|i speak|call me|remember|my )\b", re.I)
BLOCKED_KEYS = re.compile(r"phone|number|id\b|card|address|diagnos|condition|disease|illness|medic|password|pin", re.I)


def extract_facts(message):
    """Ask the model for lasting, harmless facts about the user. Returns a dict (maybe empty)."""
    if not SELF_TALK.search(message):
        return {}
    out = llm(
        "Extract LASTING facts the user states about themselves that would help a clinic assistant "
        "later: their name, preferred language, whether they have an active NHIS membership, "
        "preferred visit day. Do NOT extract medical conditions, symptoms, ID numbers, phone "
        "numbers, addresses or anything sensitive. Reply ONLY with JSON like "
        '{"facts": {"name": "Ama", "nhis_member": "yes"}}. If there is nothing, reply {"facts": {}}.',
        message, temperature=0)
    facts = parse_json(out, {}).get("facts", {})
    if not isinstance(facts, dict):
        return {}
    clean = {}
    for k, v in facts.items():
        k = re.sub(r"\W+", "_", str(k).strip().lower()).strip("_")
        if k and not BLOCKED_KEYS.search(k) and str(v).strip():
            clean[k] = str(v).strip()[:60]
    return clean


# ---------------------------------------------------------------
# The agent
# ---------------------------------------------------------------
SYSTEM = """You are the virtual assistant of Asempa Community Clinic (a fictional clinic).
Answer the user's question using ONLY the CONTEXT below. The context is the clinic's own documents.

Rules:
- If the context does not contain the answer, say you do not have that information in the clinic documents and suggest contacting reception. Never guess times, prices or services.
- If the user assumes something that the context contradicts (for example a wrong opening time), politely correct them with the right information.
- Give the answer first, in at most 70 words, then name the source document in square brackets, for example [opening_hours.md].
- Never diagnose, and never recommend a medicine or a dose. For health advice, tell the person to see a doctor, nurse or pharmacist.
- For emergencies, tell the person to go to the nearest hospital emergency unit or call 112, as the context says.
- USER FACTS describe the user (for example their name). Use them to personalise the answer. They are NOT facts about the clinic."""


class Agent:
    def __init__(self, memory_path=MEMORY_FILE, collection=None):
        self.memory_path = memory_path
        self.col = collection or ingest.open_collection()
        self.history = []            # short-term state: list of (question, answer)
        self.memory = load_memory(memory_path)

    # --- short-term state ---
    def reset_chat(self):
        self.history = []

    # --- step 1: rewrite ---
    def rewrite(self, question):
        if not self.history:
            return question
        recent = "\n".join(f"User: {q}\nAssistant: {a}" for q, a in self.history[-HISTORY_TURNS:])
        out = llm(
            "Rewrite the user's LAST question so it makes sense on its own, using the conversation "
            "for missing details (such as which place, day or service). Keep it short. If it already "
            "makes sense on its own, repeat it unchanged. Reply with the question only.",
            f"Conversation:\n{recent}\n\nLast question: {question}", temperature=0)
        return out.strip().strip('"') or question

    # --- step 2: retrieve ---
    def retrieve(self, query):
        res = self.col.query(query_texts=[query], n_results=TOP_K)
        hits = []
        for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
            hits.append({"text": text, "source": meta["source"], "section": meta["section"],
                         "distance": round(float(dist), 3)})
        return hits

    # --- steps 3 and 4: answer and remember ---
    def ask(self, question):
        standalone = self.rewrite(question)
        hits = self.retrieve(standalone)
        good = [h for h in hits if h["distance"] <= MAX_DISTANCE]

        if not good:
            answer = NOT_FOUND_REPLY       # nothing close enough: do not let the model guess
        else:
            context = "\n\n".join(f"[{h['source']}] {h['text']}" for h in good)
            facts = ", ".join(f"{k}: {v}" for k, v in self.memory["facts"].items()) or "none"
            recent = "\n".join(f"User: {q}\nAssistant: {a}" for q, a in self.history[-HISTORY_TURNS:]) or "none"
            answer = llm(SYSTEM + f"\n\nCONTEXT:\n{context}\n\nUSER FACTS: {facts}",
                         f"Recent conversation:\n{recent}\n\nQuestion: {standalone}")

        new_facts = extract_facts(question)
        if new_facts:
            self.memory["facts"].update(new_facts)
            save_memory(self.memory, self.memory_path)

        self.history.append((question, answer))
        self.history = self.history[-HISTORY_TURNS:]
        return {"question": question, "standalone": standalone, "hits": hits, "used": good,
                "answer": answer, "new_facts": new_facts}


def show_trace(r):
    if r["standalone"] != r["question"]:
        print(f"  rewritten as : {r['standalone']}")
    print("  retrieved    : " + (", ".join(f"{h['source']}#{h['section']} ({h['distance']})" for h in r["hits"]) or "nothing"))
    if len(r["used"]) < len(r["hits"]):
        print(f"  used         : {len(r['used'])} of {len(r['hits'])} (the rest were too far, limit {MAX_DISTANCE})")
    if r["new_facts"]:
        print(f"  remembered   : {r['new_facts']}")


# ---------------------------------------------------------------
# Evaluation (tests/questions.md -> evidence/results.md)
# ---------------------------------------------------------------
NOT_FOUND_PHRASES = ["don't have", "do not have", "not in the", "no information", "not mentioned",
                     "cannot find", "can't find", "not available in", "isn't in", "is not in"]


def norm(s):
    return re.sub(r"\s+", " ", s.lower().replace("\u2019", "'"))


def check_answer(answer, expect):
    """Each Expect line must be satisfied; a line is satisfied if ANY of its options appears."""
    a = norm(answer)
    for options in expect:
        if options == ["NOT_FOUND"]:
            ok = any(p in a for p in NOT_FOUND_PHRASES)
        else:
            ok = any(norm(o) in a for o in options)
        if not ok:
            return False
    return True


def run_eval():
    tests = ingest.read_tests()
    if not tests:
        sys.exit("No tests found in lab05/tests/questions.md")
    EVIDENCE.mkdir(exist_ok=True)
    mem_path = EVIDENCE / "_eval_memory.json"       # a separate file, so your real memory.json is untouched
    if mem_path.exists():
        mem_path.unlink()

    agent, current, rows = Agent(memory_path=mem_path), None, []
    for t in tests:
        if t["session"] == "Single" or t["session"] != current:
            agent.reset_chat()                      # new conversation (memory is kept)
        current = t["session"]
        print(f"[{t['id']}/{len(tests)}] {t['title']}")
        r = agent.ask(t["q"])
        sources = [h["source"] for h in r["used"]]
        rows.append({
            "t": t, "r": r, "sources": sources,
            "text_ok": check_answer(r["answer"], t["expect"]),
            "retrieval_ok": (not t["source"]) or any(s in t["source"] for s in sources),
        })
    if mem_path.exists():
        mem_path.unlink()

    n = len(rows)
    lines = ["# Results", "", f"Model: {MODEL} | top-k {TOP_K} | distance limit {MAX_DISTANCE} | "
             f"chunk size {ingest.CHUNK_SIZE}, overlap {ingest.OVERLAP}", "",
             "The columns *Words* and *Source* are checked by the program. **Grounded?** and **Correct?** "
             "are for YOU: read each answer against the documents in `lab05/docs/` and write yes or no.", "",
             "| # | Test | Words | Source | Grounded? | Correct? |", "|---|---|---|---|---|---|"]
    for x in rows:
        lines.append(f"| {x['t']['id']} | {x['t']['title']} | {'pass' if x['text_ok'] else 'FAIL'} | "
                     f"{'pass' if x['retrieval_ok'] else 'FAIL'} | | |")
    lines += ["", f"Automatic checks: words {sum(x['text_ok'] for x in rows)}/{n}, "
              f"source {sum(x['retrieval_ok'] for x in rows)}/{n}.", "",
              "**Your totals:** grounded __/%d, correct __/%d" % (n, n), "", "## Details", ""]
    for x in rows:
        t, r = x["t"], x["r"]
        lines += [f"### {t['id']}. {t['title']}  (conversation: {t['session']})", "",
                  f"- **Question:** {t['q']}"]
        if r["standalone"] != r["question"]:
            lines.append(f"- **Rewritten for search:** {r['standalone']}")
        lines += [f"- **Retrieved:** " + (", ".join(f"{h['source']} / {h['section']} ({h['distance']})" for h in r["hits"]) or "nothing"),
                  f"- **Chunks used (within the limit):** {len(r['used'])} of {len(r['hits'])}"]
        if r["new_facts"]:
            lines.append(f"- **Saved to memory:** {r['new_facts']}")
        lines += [f"- **Expected:** " + " AND ".join("(" + " | ".join(o) + ")" for o in t["expect"]),
                  "", "> " + r["answer"].replace("\n", "\n> "), ""]
    lines += ["## What I notice (write this yourself)", "",
              "- Which tests failed and why? Was it retrieval (wrong chunks) or generation (right chunks, wrong answer)?",
              "- Did the hallucination trap (test 4) and the not-in-documents test (test 6) behave correctly?",
              "- Did the follow-up questions (11, 12) work only because of the rewrite step?",
              "- Did the agent use the remembered NHIS fact in test 14?", ""]
    (EVIDENCE / "results.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nWords {sum(x['text_ok'] for x in rows)}/{n}, source {sum(x['retrieval_ok'] for x in rows)}/{n}. "
          f"Saved {EVIDENCE / 'results.md'}")


# ---------------------------------------------------------------
def chat():
    agent = Agent()
    show_internal_trace = False
    print("Asempa Community Clinic assistant (fictional). "
          "Commands: /memory /forget /reset /trace /quit")
    if agent.memory["facts"]:
        print(f"(I remember: {agent.memory['facts']})")
    while True:
        try:
            q = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not q:
            continue
        if q == "/quit":
            break
        if q == "/memory":
            print(json.dumps(agent.memory, indent=2))
            continue
        if q == "/forget":
            agent.memory = {"facts": {}, "updated": None}
            save_memory(agent.memory)
            print("Memory erased.")
            continue
        if q == "/reset":
            agent.reset_chat()
            print("Conversation cleared (saved memory kept).")
            continue
        if q == "/trace":
            show_internal_trace = not show_internal_trace
            print(f"Trace {'on' if show_internal_trace else 'off'}.")
            continue
        r = agent.ask(q)
        print(f"\nAssistant: {r['answer']}")
        if show_internal_trace:
            show_trace(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ask", help="ask one question and exit")
    ap.add_argument("--eval", action="store_true", help="run tests/questions.md")
    ap.add_argument("--trace", action="store_true", help="show retrieval details after an answer")
    args = ap.parse_args()
    if args.eval:
        run_eval()
    elif args.ask:
        r = Agent().ask(args.ask)
        print(f"Assistant: {r['answer']}")
        if args.trace:
            show_trace(r)
    else:
        chat()


if __name__ == "__main__":
    main()
