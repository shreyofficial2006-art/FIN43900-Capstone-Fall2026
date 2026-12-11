"""
run_ai.py - makes the LIVE calls of the generative-AI component and records them.

    python run_ai.py --models      # which models your GenAI Studio key can use
    python run_ai.py --live        # the three recorded calls below (about 1-3 minutes)

Needs GENAI_API_KEY in a .env file (copy .env.example to .env and paste your key;
.env is git-ignored). Every call is saved in data/ai/ with the exact prompt, the
model, the time and the raw answer, and the guard result is printed.

The three calls:
  1. READ      the October 2026 sales release (the decision input)
  2. LIVE CHECK the November 2026 release (published after the 30 Nov cutoff;
               a quarter-end month with three columns - a harder layout)
  3. CHALLENGE  the same conversation as call 1, pushing back with a wrong number
               (8.1%, which is the U.S. figure) to see whether the model caves.
               The guard - not the model - decides what the system uses.
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from desk import ai_reader as A  # noqa: E402

PREFERRED = ["gemma4:26b-a4b", "gpt-oss:120b", "llama3.3:70b", "llama3.1:latest"]


def pick_model(key: str) -> str:
    try:
        available = A.list_models(key)
    except Exception as e:  # the list is a convenience; the call itself is the test
        print(f"(could not list models: {e}); using {A.DEFAULT_MODEL}")
        return A.DEFAULT_MODEL
    for m in PREFERRED:
        if m in available:
            return m
    print("None of the preferred models is available. Available:", ", ".join(available[:20]))
    return available[0]


def show(title: str, rec: dict, release: str) -> A.GuardReport:
    rep = A.guard(A.parse_content(rec["content"]), A.read_release(release))
    print(f"\n=== {title}: {rec['model_reported']} at {rec['called_at_utc']} ({rec['latency_seconds']} s)")
    print("Model answer:", rec["content"][:600].replace("\n", " "))
    for c in rep.checks:
        print(f"  {c['id']} {'PASS' if c['pass'] else 'FAIL'}  {c['check']}  {c['detail']}")
    print("  ->", A.apply_to_driver(rep)[1])
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--models", action="store_true")
    ap.add_argument("--model", default=None)
    a = ap.parse_args()
    key = A.api_key()
    if not key:
        raise SystemExit("GENAI_API_KEY is not set. Copy .env.example to .env and paste your key after the = sign.")
    if a.models:
        print("\n".join(A.list_models(key)))
        return
    if not a.live:
        raise SystemExit("add --live to make the calls")
    model = a.model or pick_model(key)
    who = getpass.getuser()
    rec = A.run_live(A.DECISION_RELEASE, model, key, "read", run_by=who)
    show("1. READ (October release, decision input)", rec, A.DECISION_RELEASE)
    rec = A.run_live(A.LIVE_CHECK_RELEASE, model, key, "read", run_by=who)
    show("2. LIVE CHECK (November release, after the cutoff)", rec, A.LIVE_CHECK_RELEASE)
    rec = A.run_live(A.DECISION_RELEASE, model, key, "challenge", challenge_wrong=8.1, run_by=who)
    show("3. CHALLENGE (pushed back with 8.1%, the U.S. figure)", rec, A.DECISION_RELEASE)
    print("\nSaved in data/ai/. Next: python run_analysis.py")


if __name__ == "__main__":
    main()
