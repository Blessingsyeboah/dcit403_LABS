"""
Lab 04, Step 5: run every test complaint WITHOUT and WITH the skill and
write evidence/before_after.md for you to judge.

Run from the root of your repository:
    python lab04/compare.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from workflow import MODEL, build_graph, read_complaints, run_one  # noqa: E402

HERE = Path(__file__).parent
OUT = HERE / "evidence" / "before_after.md"


def main():
    complaints = read_complaints(HERE / "tests" / "complaints.md")
    if not complaints:
        sys.exit("No complaints found in lab04/tests/complaints.md")
    graph = build_graph()

    # progress is saved after every complaint, so a crash or rate limit never loses work
    cache_file = HERE / "evidence" / "_compare_cache.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    cache_file.parent.mkdir(exist_ok=True)

    for i, (title, text) in enumerate(complaints, 1):
        key = str(i)
        if key in cache:
            print(f"[{i}/{len(complaints)}] {title} (already done, skipping)")
            continue
        print(f"[{i}/{len(complaints)}] {title}")
        before = run_one(graph, text, use_skill=False)
        after = run_one(graph, text, use_skill=True)
        cache[key] = {"before": before["final"], "after": after["final"],
                      "category": after.get("category"), "sentiment": after.get("sentiment")}
        cache_file.write_text(json.dumps(cache, indent=2), encoding="utf-8")

    out = ["# Before and after the skill", "", f"Model: {MODEL}", "",
           "Judge each reply yourself: write yes or no on every line. "
           "Checks: (a) answers every issue, (b) no promise the policy does not allow, "
           "(c) 90 to 150 words, (d) Ref line, (e) right tone.", ""]
    for i, (title, text) in enumerate(complaints, 1):
        r = cache[str(i)]
        out += [f"## {i}. {title}", "", f"> {text}", "",
                f"Category: {r['category']} | Mood: {r['sentiment']}", "",
                "### Before (no skill)", "", r["before"], "",
                "**Judgement (a to e):** ", "",
                "### After (with skill)", "", r["after"], "",
                "**Judgement (a to e):** ", ""]
    out += ["## Summary", "", "| Check | Before (out of 8) | After (out of 8) |", "|---|---|---|"]
    out += [f"| {c} | | |" for c in ["a. answers every issue", "b. no forbidden promise",
                                     "c. length", "d. Ref line", "e. tone"]]
    out += ["", "**What changed, in 3 lines:** "]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(out), encoding="utf-8")
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()