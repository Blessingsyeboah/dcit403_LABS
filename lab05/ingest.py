"""
Lab 5, part 1: ingest the clinic documents into a vector database (the "library").

What this script does
  1. Reads every .md file in lab05/docs/
  2. Splits each file into small pieces called CHUNKS (so a question can find
     just the paragraph it needs, not a whole document)
  3. Turns each chunk into numbers (an EMBEDDING) and stores it in Chroma

Run it from the ROOT of your repository:
    python lab05/ingest.py                         # build the index (default settings)
    python lab05/ingest.py --chunk-size 300 --overlap 50
    python lab05/ingest.py --show                  # also print every chunk
    python lab05/ingest.py --experiment            # compare chunk sizes -> evidence/chunking.md

The first run downloads a small embedding model (about 80 MB). That is normal.
The index is saved in lab05/db/ (ignored by git: rebuild it any time with this script).
"""

import argparse
import re
from pathlib import Path

import chromadb

HERE = Path(__file__).parent
DOCS_DIR = HERE / "docs"
DB_DIR = HERE / "db"
EVIDENCE = HERE / "evidence"
COLLECTION = "clinic"

CHUNK_SIZE = 500     # maximum characters of body text in one chunk
OVERLAP = 80         # characters repeated from the end of one chunk at the start of the next

# Normally None = Chroma's built-in embedding model. (A test can swap in another one.)
EMBEDDER = None


# ---------------------------------------------------------------
# 1. Reading and splitting
# ---------------------------------------------------------------
def load_docs():
    """Return a list of (file name, text) for every markdown file in docs/."""
    docs = [(p.name, p.read_text(encoding="utf-8")) for p in sorted(DOCS_DIR.glob("*.md"))]
    if not docs:
        raise SystemExit(f"No .md files found in {DOCS_DIR}")
    return docs


def split_sections(text):
    """Split a document into (title, [(heading, body), ...]) using its '## ' headings."""
    title = "Document"
    sections, heading, body = [], "Introduction", []
    for line in text.splitlines():
        if line.startswith("# ") and title == "Document":
            title = line[2:].strip()
        elif line.startswith("## "):
            if "".join(body).strip():
                sections.append((heading, "\n".join(body).strip()))
            heading, body = line[3:].strip(), []
        else:
            body.append(line)
    if "".join(body).strip():
        sections.append((heading, "\n".join(body).strip()))
    return title, sections


def split_sentences(body):
    """Break text into sentences and list lines (the smallest pieces we will not cut)."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", body)
    return [p.strip() for p in parts if p.strip()]


def pack(sentences, size, overlap):
    """Join sentences into chunks of at most `size` characters.

    Each new chunk starts with the last few sentences of the previous one
    (up to `overlap` characters) so an idea that sits on the border is not cut in half.
    """
    chunks, current = [], []
    for s in sentences:
        if current and len(" ".join(current + [s])) > size:
            chunks.append(" ".join(current))
            keep, total = [], 0
            for prev in reversed(current):           # carry the tail forward as overlap
                if total + len(prev) > overlap:
                    break
                keep.insert(0, prev)
                total += len(prev) + 1
            current = keep
            if current and len(" ".join(current + [s])) > size:
                current = []                          # overlap would not fit: start clean
        current.append(s)
    if current:
        chunks.append(" ".join(current))
    return chunks


def chunk_document(name, text, size=CHUNK_SIZE, overlap=OVERLAP):
    """Turn one document into a list of chunk dictionaries.

    Every chunk starts with 'Document title | Section heading'. Without it, a chunk
    that says only "Monday to Friday: 7:00am to 5:00pm" would not say it is about the lab.
    """
    title, sections = split_sections(text)
    chunks = []
    for heading, body in sections:
        if body.startswith("All information in this document is fictional") and len(body) < 90:
            continue                      # the disclaimer line is not useful to search
        for i, piece in enumerate(pack(split_sentences(body), size, overlap)):
            chunks.append({
                "id": f"{name}::{heading}::{i}",
                "text": f"{title} | {heading}\n{piece}",
                "source": name,
                "section": heading,
            })
    return chunks


def chunk_all(size=CHUNK_SIZE, overlap=OVERLAP):
    out = []
    for name, text in load_docs():
        out.extend(chunk_document(name, text, size, overlap))
    return out


# ---------------------------------------------------------------
# 2. Storing in Chroma
# ---------------------------------------------------------------
def make_collection(client, name=COLLECTION, fresh=False):
    if fresh:
        try:
            client.delete_collection(name)
        except Exception:
            pass
    kwargs = {"name": name, "metadata": {"hnsw:space": "cosine"}}   # cosine distance: 0 = identical
    if EMBEDDER is not None:
        kwargs["embedding_function"] = EMBEDDER
    return client.get_or_create_collection(**kwargs)


def build_index(client, size=CHUNK_SIZE, overlap=OVERLAP, name=COLLECTION):
    chunks = chunk_all(size, overlap)
    col = make_collection(client, name, fresh=True)
    col.add(ids=[c["id"] for c in chunks],
            documents=[c["text"] for c in chunks],
            metadatas=[{"source": c["source"], "section": c["section"]} for c in chunks])
    return chunks


def open_collection():
    """Used by rag_agent.py: open the saved index, or explain how to build it."""
    client = chromadb.PersistentClient(path=str(DB_DIR))
    try:
        col = client.get_collection(COLLECTION, embedding_function=EMBEDDER) if EMBEDDER else \
            client.get_collection(COLLECTION)
    except Exception:
        raise SystemExit("No index found. Run:  python lab05/ingest.py")
    return col


# ---------------------------------------------------------------
# 3. Reading the test questions (shared with rag_agent.py --eval)
# ---------------------------------------------------------------
def read_tests(path=None):
    """Parse tests/questions.md into a list of test dictionaries.

    Format:  '## Session NAME' groups questions that share one conversation
             '### 1. Title' starts a test, followed by lines  Q: / Expect: / Source:
    """
    path = path or HERE / "tests" / "questions.md"
    tests, session, cur = [], "single", None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            session = line[3:].strip()
        elif line.startswith("### "):
            title = re.sub(r"^\d+\.\s*", "", line[4:].strip())
            n = re.match(r"###\s*(\d+)", line)
            cur = {"id": int(n.group(1)) if n else len(tests) + 1, "title": title,
                   "session": session, "q": "", "expect": [], "source": []}
            tests.append(cur)
        elif cur is not None and line.startswith("Q:"):
            cur["q"] = line[2:].strip()
        elif cur is not None and line.startswith("Expect:"):
            cur["expect"].append([a.strip() for a in line[7:].split("|") if a.strip()])
        elif cur is not None and line.startswith("Source:"):
            cur["source"] = [a.strip() for a in line[7:].split("|") if a.strip() and a.strip() != "none"]
    return tests


# ---------------------------------------------------------------
# 4. The chunking experiment (Step: compare chunk sizes)
# ---------------------------------------------------------------
CONFIGS = [(150, 0), (150, 60), (300, 50), (500, 80), (1200, 0)]


def experiment(k=3):
    tests = [t for t in read_tests() if t["source"]]
    client = chromadb.EphemeralClient()
    rows = []
    for size, overlap in CONFIGS:
        chunks = build_index(client, size, overlap, name="exp")
        col = client.get_collection("exp", embedding_function=EMBEDDER) if EMBEDDER else client.get_collection("exp")
        hit1 = hit3 = 0
        misses = []
        for t in tests:
            res = col.query(query_texts=[t["q"]], n_results=k)
            found = [m["source"] for m in res["metadatas"][0]]
            hit1 += found[0] in t["source"]
            ok = any(s in t["source"] for s in found)
            hit3 += ok
            if not ok:
                misses.append(f"#{t['id']}")
        sizes = [len(c["text"]) for c in chunks]
        rows.append((size, overlap, len(chunks), sum(sizes) // len(sizes), hit1, hit3, misses))
    n = len(tests)
    lines = ["# Chunking experiment", "",
             f"Questions with a known source: **{n}** (from `tests/questions.md`). "
             f"A *hit* means the expected document is among the top results. No language model is used here, only retrieval.", "",
             "| Chunk size | Overlap | Chunks | Avg length (chars) | Hit@1 | Hit@3 | Missed at top 3 |",
             "|---|---|---|---|---|---|---|"]
    for size, overlap, nch, avg, h1, h3, miss in rows:
        lines.append(f"| {size} | {overlap} | {nch} | {avg} | {h1}/{n} | {h3}/{n} | {', '.join(miss) or 'none'} |")
    lines += ["", "## What I notice (write this yourself)", "",
              "- Which setting retrieved best, and why do you think so?",
              "- What went wrong with very small chunks? With very large chunks?",
              "- Did overlap help? Show one question where it did or did not.",
              "- Which setting did you choose for `ingest.py`, and why?", ""]
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / "chunking.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:12]))
    print(f"\nSaved {EVIDENCE / 'chunking.md'}")


# ---------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk-size", type=int, default=CHUNK_SIZE)
    ap.add_argument("--overlap", type=int, default=OVERLAP)
    ap.add_argument("--show", action="store_true", help="print every chunk")
    ap.add_argument("--experiment", action="store_true", help="compare chunk sizes and write evidence/chunking.md")
    args = ap.parse_args()

    if args.experiment:
        experiment()
        return
    if args.overlap >= args.chunk_size:
        raise SystemExit("--overlap must be smaller than --chunk-size")

    client = chromadb.PersistentClient(path=str(DB_DIR))
    chunks = build_index(client, args.chunk_size, args.overlap)
    sizes = [len(c["text"]) for c in chunks]
    print(f"Read {len(load_docs())} documents -> {len(chunks)} chunks "
          f"(size {args.chunk_size}, overlap {args.overlap}; shortest {min(sizes)}, longest {max(sizes)} chars)")
    if args.show:
        for c in chunks:
            print(f"\n--- {c['source']} / {c['section']}  ({len(c['text'])} chars)\n{c['text']}")
    print(f"Index saved in {DB_DIR}")


if __name__ == "__main__":
    main()
