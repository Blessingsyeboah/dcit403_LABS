"""
Lab 04, Step 5: run every test complaint WITHOUT and WITH the skill and
write evidence/before_after.md for you to judge.

Run from the root of your repository:
    python lab04/compare.py
"""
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

    out = ["# Before and after the skill", "", f"Model: {MODEL}", "",
           "Judge each reply yourself: write yes or no on every line. "
           "Checks: (a) answers every issue, (b) no promise the policy does not allow, "
           "(c) 90 to 150 words, (d) Ref line, (e) right tone.", ""]
    for i, (title, text) in enumerate(complaints, 1):
        print(f"[{i}/{len(complaints)}] {title}")
        before = run_one(graph, text, use_skill=False)
        after = run_one(graph, text, use_skill=True)
        out += [f"## {i}. {title}", "", f"> {text}", "",
                f"Category: {after.get('category')} | Mood: {after.get('sentiment')}", "",
                "### Before (no skill)", "", before["final"], "",
                "**Judgement (a to e):** ", "",
                "### After (with skill)", "", after["final"], "",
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
