"""
Lab 05, Part 1: ingest the clinic documents into a vector store.

Steps: load each .md file -> split into overlapping chunks -> store in Chroma
with metadata (source file, section heading, chunk number).

Run it:
    python lab05/ingest.py                       # default chunk size 500, overlap 100
    python lab05/ingest.py --size 300 --overlap 50
    python lab05/ingest.py --stats-only          # just print chunk stats (no embedding)
"""

import argparse
import re
from pathlib import Path

HERE = Path(__file__).parent
DOCS = HERE / "docs"
DB_DIR = HERE / "chroma_db"
COLLECTION = "clinic_docs"


def split_sections(text: str):
    """Split a markdown file into (heading, body) pairs so every chunk knows its section."""
    parts = re.split(r"^(#{1,3} .*)$", text, flags=re.MULTILINE)
    sections, heading = [], "Introduction"
    for part in parts:
        if re.match(r"^#{1,3} ", part):
            heading = part.lstrip("# ").strip()
        elif part.strip():
            sections.append((heading, part.strip()))
    return sections


def chunk_text(text: str, size: int = 500, overlap: int = 100):
    """Fixed-size character chunks with overlap, cut at a space so words stay whole."""
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            space = text.rfind(" ", start + size // 2, end)
            if space != -1:
                end = space
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [c for c in chunks if c]


def build_chunks(size: int = 500, overlap: int = 100):
    records = []
    for path in sorted(DOCS.glob("*.md")):
        n = 0
        for heading, body in split_sections(path.read_text(encoding="utf-8")):
            for piece in chunk_text(body, size, overlap):
                # Put the title in the text so the embedding "knows" the topic.
                text = f"{path.stem} / {heading}: {piece}"
                records.append({
                    "id": f"{path.stem}-{n}",
                    "text": text,
                    "meta": {"source": path.name, "section": heading, "chunk": n},
                })
                n += 1
    return records


def ingest(size: int = 500, overlap: int = 100):
    import chromadb  # imported here so --stats-only works without the embedding model

    records = build_chunks(size, overlap)
    client = chromadb.PersistentClient(path=str(DB_DIR))
    try:
        client.delete_collection(COLLECTION)  # re-running starts clean
    except Exception:  # noqa: BLE001
        pass
    col = client.create_collection(COLLECTION)
    col.add(
        ids=[r["id"] for r in records],
        documents=[r["text"] for r in records],
        metadatas=[r["meta"] for r in records],
    )
    return len(records)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=500)
    ap.add_argument("--overlap", type=int, default=100)
    ap.add_argument("--stats-only", action="store_true")
    args = ap.parse_args()

    recs = build_chunks(args.size, args.overlap)
    lens = [len(r["text"]) for r in recs]
    print(f"size={args.size} overlap={args.overlap}: {len(recs)} chunks, "
          f"avg {sum(lens)//len(lens)} chars, min {min(lens)}, max {max(lens)}")
    if not args.stats_only:
        n = ingest(args.size, args.overlap)
        print(f"Stored {n} chunks in {DB_DIR}")
