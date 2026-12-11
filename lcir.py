"""
lcir.py - runs the Locked Changed-Input Record (capstone base requirement 4).

    python lcir.py            # the one official run
    python lcir.py --check    # re-verify the saved record without running again

Order the course requires, enforced here:
  1. docs/lcir/prediction.md is written by the student with AI OFF and COMMITTED
     to git first. This script refuses to run if the file has uncommitted edits,
     if it was never committed, or if a field is missing.
  2. The run is AI-closed: the AI release reader is replayed from its recorded
     call (no live AI request), and nothing is edited between base and change.
  3. The result - before/after numbers, actual directions, decision effect and a
     field-by-field reconciliation with the prediction - is written to
     docs/lcir/result.md and output/lcir_result.json with the prediction's
     commit hash and time and the run's own time. The first run is the record:
     the script refuses to overwrite it.
"""
from __future__ import annotations

import argparse
import json
import platform
import re
import subprocess
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from desk.system import Scenario, run_system  # noqa: E402

PRED = ROOT / "docs" / "lcir" / "prediction.md"
RESULT_MD = ROOT / "docs" / "lcir" / "result.md"
RESULT_JSON = ROOT / "output" / "lcir_result.json"

INPUTS = {
    # name: (Scenario field, units, lower bound, upper bound, how to read the old value)
    "cost_price": ("cost_price", "USD per share", 50.0, 3000.0),
    "comp_fy2027": ("comp_fy2027", "decimal per year (0.03 = 3%)", -0.02, 0.12),
    "terminal_growth": ("terminal_growth", "decimal per year (0.025 = 2.5%)", 0.015, 0.035),
    "loss_limit": ("loss_limit", "decimal (-0.15 = -15%)", -0.40, -0.05),
}
DIRECTIONS = {"up", "down", "no change"}
FIELDS = ["input", "new_value", "expected_cost_value_direction", "expected_cost_expected_return_direction",
          "expected_cost_weight_direction", "expected_action", "why", "predicted_by",
          "ai_used_for_this_prediction", "written_at"]


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def parse_prediction(text: str) -> dict:
    m = re.search(r"```text\s*\n(.*?)```", text, re.S)
    if not m:
        raise SystemExit("prediction.md: the ```text box with your answers is missing")
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip()
    missing = [f for f in FIELDS if not out.get(f)]
    if missing:
        raise SystemExit("prediction.md: fill in " + ", ".join(missing) + " - then commit, then run again")
    if out["input"] not in INPUTS:
        raise SystemExit(f"prediction.md: input must be one of {', '.join(INPUTS)}")
    try:
        out["new_value"] = float(out["new_value"].replace("$", "").replace(",", ""))
    except ValueError:
        raise SystemExit("prediction.md: new_value must be a number")
    _, units, lo, hi = INPUTS[out["input"]]
    if not lo <= out["new_value"] <= hi:
        raise SystemExit(f"prediction.md: new_value must be between {lo} and {hi} ({units})")
    for k in ["expected_cost_value_direction", "expected_cost_expected_return_direction",
              "expected_cost_weight_direction"]:
        if out[k].lower() not in DIRECTIONS:
            raise SystemExit(f"prediction.md: {k} must be up, down or no change")
        out[k] = out[k].lower()
    if out["ai_used_for_this_prediction"].lower() not in {"no", "none"}:
        raise SystemExit("prediction.md: the prediction must be written with AI off")
    return out


def committed_state() -> dict:
    rel = PRED.relative_to(ROOT).as_posix()
    if git("status", "--porcelain", "--", rel):
        raise SystemExit("prediction.md has uncommitted changes: commit (and push) it BEFORE the run")
    log = git("log", "-1", "--format=%H|%cI|%an", "--", rel)
    if not log:
        raise SystemExit("prediction.md has never been committed: commit (and push) it BEFORE the run")
    h, t, author = log.split("|")
    pushed = bool(git("branch", "-r", "--contains", h)) if git("remote") else False
    return {"commit": h, "committed_at": t, "author": author, "pushed": pushed}


def direction(before: float, after: float, eps: float) -> str:
    if after > before + eps:
        return "up"
    if after < before - eps:
        return "down"
    return "no change"


def snapshot(r) -> dict:
    return {"cost_value_base": r.valuations["base"].price, "cost_expected_return": r.implied["base"],
            "cost_required_return": r.required_return, "cost_weight": r.cost_weight,
            "weights": r.weights, "modeled_return": r.decision.result.exp_return,
            "worst_12m": r.decision.result.worst12, "status": r.status, "action": r.action,
            "action_detail": r.action_detail, "entry_price": r.entry_price,
            "contract_ok": r.contract_ok, "price": r.price}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify the saved record, do not run")
    ap.add_argument("--render", action="store_true", help="re-render result.md from the saved JSON")
    a = ap.parse_args()
    pred = parse_prediction(PRED.read_text(encoding="utf-8"))
    state = committed_state()
    if a.render:
        rec = json.loads(RESULT_JSON.read_text(encoding="utf-8"))
        RESULT_MD.write_text(render(rec), encoding="utf-8")
        print("re-rendered docs/lcir/result.md from output/lcir_result.json (numbers unchanged)")
        return
    if a.check:
        if not RESULT_JSON.exists():
            raise SystemExit("no saved run yet")
        saved = json.loads(RESULT_JSON.read_text(encoding="utf-8"))
        same = saved["prediction_commit"] == state["commit"]
        print(f"saved run {saved['run_at_utc']} used prediction commit {saved['prediction_commit'][:10]}; "
              f"current prediction commit {state['commit'][:10]} -> {'MATCH' if same else 'CHANGED AFTER THE RUN'}")
        return
    if RESULT_JSON.exists():
        raise SystemExit("A Locked Changed-Input run already exists (output/lcir_result.json). The first run is "
                         "the record; use --check to verify it.")
    run_at = datetime.now(timezone.utc)
    if datetime.fromisoformat(state["committed_at"]) >= run_at:
        raise SystemExit("the prediction commit is not earlier than the run")
    field, units, _, _ = INPUTS[pred["input"]]
    base = run_system(Scenario(label="Base"))                       # AI replayed, never live
    old = {"cost_price": base.price, "comp_fy2027": base.comp_fy2027_used,
           "terminal_growth": base.valuations["base"].parameters["terminalGrowth"],
           "loss_limit": base.scenario.loss_limit}[pred["input"]]
    changed = run_system(replace(Scenario(label="Changed input"), **{field: pred["new_value"]}))
    b, c = snapshot(base), snapshot(changed)
    actual = {
        "expected_cost_value_direction": direction(b["cost_value_base"], c["cost_value_base"], 0.005),
        "expected_cost_expected_return_direction": direction(b["cost_expected_return"], c["cost_expected_return"], 1e-5),
        "expected_cost_weight_direction": direction(b["cost_weight"], c["cost_weight"], 1e-9),
    }
    action_changed = b["action"] != c["action"] or b["weights"] != c["weights"]
    pred_action_same = pred["expected_action"].strip().lower().startswith("same")
    recon = [{"item": k.replace("expected_", "").replace("_direction", "").replace("_", " "),
              "predicted": pred[k], "actual": actual[k], "match": pred[k] == actual[k]} for k in actual]
    recon.append({"item": "committee action", "predicted": pred["expected_action"],
                  "actual": "changes" if action_changed else "same",
                  "match": pred_action_same == (not action_changed)})
    rec = {"prediction": pred, "prediction_commit": state["commit"], "prediction_committed_at": state["committed_at"],
           "prediction_author": state["author"], "prediction_pushed_before_run": state["pushed"],
           "run_at_utc": run_at.isoformat(timespec="seconds"), "python": platform.python_version(),
           "platform": platform.platform(), "input": pred["input"], "units": units, "old_value": old,
           "new_value": pred["new_value"], "before": b, "after": c, "reconciliation": recon,
           "ai_mode": "replay of the recorded call (no live AI during the run)"}
    RESULT_JSON.parent.mkdir(exist_ok=True)
    RESULT_JSON.write_text(json.dumps(rec, indent=2, default=str), encoding="utf-8")
    RESULT_MD.write_text(render(rec), encoding="utf-8")
    print(render(rec))


def _f(k, v):
    if v is None:
        return "-"
    if k in ("cost_value_base", "entry_price", "price"):
        return f"${v:,.2f}"
    if k in ("cost_expected_return", "cost_required_return", "modeled_return", "worst_12m", "cost_weight"):
        return f"{v:.2%}"
    return str(v)


def render(rec: dict) -> str:
    b, c = rec["before"], rec["after"]
    rows = "\n".join(f"| {k.replace('_', ' ')} | {_f(k, b[k])} | {_f(k, c[k])} |" for k in
                     ["price", "cost_value_base", "cost_expected_return", "cost_required_return", "entry_price",
                      "cost_weight", "modeled_return", "worst_12m", "status", "action"])
    w = lambda d: " / ".join(f"{k} {v:.0%}" for k, v in d.items())
    recon = "\n".join(f"| {r['item']} | {r['predicted']} | {r['actual']} | {'yes' if r['match'] else 'NO'} |"
                      for r in rec["reconciliation"])
    p = rec["prediction"]
    return f"""# Locked Changed-Input Record - result

Generated by `python lcir.py` on {rec['run_at_utc']} UTC (Python {rec['python']}, {rec['platform']}).
The AI release reader was replayed from its recorded call: no live AI request during this run.

| | |
|---|---|
| Prediction file | `docs/lcir/prediction.md`, commit `{rec['prediction_commit']}` by {rec['prediction_author']} at {rec['prediction_committed_at']} |
| Pushed to GitHub before the run | {'yes' if rec['prediction_pushed_before_run'] else 'not detected on this machine (check the GitHub commit time)'} |
| Input changed | `{rec['input']}`: {rec['old_value']:,.2f} -> {rec['new_value']:,.2f} ({rec['units']}) |
| AI used for the prediction | {p['ai_used_for_this_prediction']} (predicted by {p['predicted_by']}, written {p['written_at']}) |

## Before and after

| Output | Before (base) | After (changed input) |
|---|---|---|
{rows}
| allocation | {w(b['weights'])} | {w(c['weights'])} |

## Reconciliation with the prediction

| Item | Predicted | Actual | Match |
|---|---|---|---|
{recon}

Prediction reason, as written before the run: "{p['why']}"

## Diagnosis

_Written after the run, in `docs/validation-and-ai-use.md` (section 1): where the prediction and the result
agree or differ, which link in the chain carried the change, and why the action did or did not move._
"""


if __name__ == "__main__":
    main()
