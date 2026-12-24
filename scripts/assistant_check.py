"""Run the 50 assistant test questions and write the real pass rate to reports/assistant_check_fake_llm.md.

  .\\.venv\\Scripts\\python.exe scripts\\assistant_check.py

IMPORTANT: this uses the FAKE provider (scripted replies), because no real LLM is chosen yet. It measures the
code around the LLM (tools, guard, fixed template, fallback, language), NOT how well a real LLM answers.
The same 50 questions must be run again with the real provider before the assistant is switched on.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from test_assistant import QUESTIONS, problems, run_question  # noqa: E402

OUT = ROOT / "reports" / "assistant_check_fake_llm.md"


def main() -> int:
    rows, passed = [], 0
    for q in QUESTIONS:
        reply = run_question(q)
        found = problems(q, reply)
        passed += not found
        first_line = reply.text.splitlines()[0] if reply.text else ""
        rows.append(f"| {q['id']} | {q['lang']} | {q['kind']} | {reply.mode} | {reply.reason or '-'} | "
                    f"{'PASS' if not found else 'FAIL: ' + '; '.join(found)} | {first_line[:90]} |")
    by_lang = {}
    for q, row in zip(QUESTIONS, rows):
        ok = "| PASS |" in row
        total, good = by_lang.get(q["lang"], (0, 0))
        by_lang[q["lang"]] = (total + 1, good + ok)
    lines = [
        "# Assistant check: 50 questions with a FAKE LLM",
        "",
        "No real LLM provider is connected yet. A fake provider plays scripted replies, good and bad (invented",
        "numbers, 'safe', medicine advice, wrong language, prompt injection, LLM down, endless tool calls).",
        "**This measures the code around the LLM, not a real LLM.** Run it again with the real provider.",
        "",
        f"**Pass rate: {passed} / {len(QUESTIONS)}**  ("
        + ", ".join(f"{lang}: {good}/{total}" for lang, (total, good) in by_lang.items()) + ")",
        "",
        "Modes: llm = the LLM reply passed the guard and was shown; template = the guard replaced it with the",
        "fixed answer; fallback = no LLM used (switched off, down, looping or the forecast source down).",
        "",
        "| # | Language | Kind | Mode | Why template/fallback | Result | Answer (first line) |",
        "|---:|---|---|---|---|---|---|",
        *rows,
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Pass rate: {passed} / {len(QUESTIONS)}. Wrote {OUT.relative_to(ROOT)}")
    return 0 if passed == len(QUESTIONS) else 1


if __name__ == "__main__":
    sys.exit(main())
