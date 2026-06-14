"""    python main.py centralize                         # show the knowledge brief
       python main.py ask "what is the refund window?"   # answer, offline, no key
       python main.py ask "..." --claude                 # fluent synthesis with Claude
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from app import report
from app.llm import ClaudeAnswerer, HeuristicAnswerer
from app.pipeline import ask, centralize

DATA = str(Path(__file__).resolve().parent / "data")


def cmd_centralize() -> int:
    kb = centralize(DATA, date.today())
    print(report.render_markdown(report.build(kb), kb))
    return 0


def cmd_ask(question: str, use_claude: bool) -> int:
    kb = centralize(DATA, date.today())
    answerer = ClaudeAnswerer() if use_claude else HeuristicAnswerer()
    a = ask(kb, question, answerer=answerer)
    print(f"\nQ: {a.question}\n\n{a.text}\n")
    if a.abstained:
        return 0
    if a.conflict is not None:
        print("[!] contested topic, the sources disagree")
    if a.stale:
        print("[!] a cited source is stale")
    print("\nsources:")
    for c in a.citations:
        print(f"  [{c.ref}] {c.heading} (score {c.score}){' stale' if c.stale else ''}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="source-of-truth")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("centralize", help="ingest every source and print the brief")
    a = sub.add_parser("ask", help="answer one question from the centralized sources")
    a.add_argument("question")
    a.add_argument("--claude", action="store_true", help="use Claude for synthesis")

    args = p.parse_args()
    if args.cmd == "centralize":
        return cmd_centralize()
    if args.cmd == "ask":
        return cmd_ask(args.question, args.claude)
    return 1


if __name__ == "__main__":
    sys.exit(main())
