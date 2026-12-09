"""
build_docs.py - fills every number in README.md and docs/*.md from the executed output.

    python run_analysis.py && python build_docs.py

The templates live in docs_src/. Each {{token}} is replaced with a value from
output/results.json (and output/lcir_result.json once the Locked Changed-Input
run exists), so the memo, the README, the validation record and the launch post
cannot drift from what the code produced. tests/test_docs.py checks that no token
is left and that the headline numbers match the output.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "docs_src"
TARGETS = {"README.md": ROOT / "README.md", "decision-memo.md": ROOT / "docs" / "decision-memo.md",
           "validation-and-ai-use.md": ROOT / "docs" / "validation-and-ai-use.md",
           "launch-post.md": ROOT / "docs" / "launch-post.md", "data-card.md": ROOT / "docs" / "data-card.md",
           "manifest.md": ROOT / "docs" / "manifest.md"}


def pct(x, d=2):
    return f"{x * 100:.{d}f}%"


def usd(x, d=2):
    return f"${x:,.{d}f}"


def mix(w: dict) -> str:
    return " / ".join(f"{a} {v:.0%}" for a, v in w.items() if v > 1e-9)


def tokens() -> dict:
    j = json.loads((ROOT / "output" / "results.json").read_text(encoding="utf-8"))
    f = j["facts"]
    bb = j["beta_bracket"]
    ai = j.get("ai") or {}
    t = {
        "as_of": "30 November 2026", "price": usd(j["price"]),
        "value_low": usd(j["values"]["low"]), "value_base": usd(j["values"]["base"]),
        "value_high": usd(j["values"]["high"]),
        "value_low0": usd(j["values"]["low"], 0), "value_base0": usd(j["values"]["base"], 0),
        "value_high0": usd(j["values"]["high"], 0),
        "upside_base": f"{j['values']['base'] / j['price'] - 1:+.1%}",
        "implied_low": pct(j["implied"]["low"]), "implied_base": pct(j["implied"]["base"]),
        "implied_high": pct(j["implied"]["high"]), "required": pct(j["required_return"]),
        "gap_pts": f"{(j['required_return'] - j['implied']['base']) * 100:.1f}",
        "rf": pct(j["rf"]), "erp": pct(j["erp"], 1), "beta": f"{j['beta']['beta']:.2f}",
        "beta_se": f"{j['beta']['se']:.2f}",
        "beta_36": f"{bb['36 months']['beta']:.2f}", "beta_60": f"{bb['60 months (base)']['beta']:.2f}",
        "beta_120": f"{bb['120 months']['beta']:.2f}", "beta_all": f"{bb['All history']['beta']:.2f}",
        "beta_lo": f"{f['beta_lo']:.2f}", "beta_hi": f"{f['beta_hi']:.2f}",
        "required_beta_lo": pct(f["required_beta_lo"]), "required_erp_lo": pct(f["required_erp_lo"]),
        "required_erp_hi": pct(f["required_erp_hi"]),
        "reverse_g": pct(j["reverse_growth"]), "entry_price": usd(j["entry_price"], 0),
        "tv_share": f"{j['terminal_share']:.0%}", "wacc_base": pct(j["wacc"]["base"]),
        "gs2": pct(j["gs2"]), "comp_used": pct(j["comp_fy2027_used"]),
        "comp_source": j["comp_source"],
        "weights": mix(j["weights"]), "modeled_return": pct(j["modeled_return"]),
        "worst12": pct(j["worst_12m"], 1), "status": j["status"], "vol": pct(j["vol"]),
        "four_fund": mix(j["four_fund_weights"]), "four_fund_return": pct(j["four_fund_return"]),
        "history_mu": pct(j["history_mu"]), "history_mix": mix(f["history_mix"]),
        "history_return": pct(f["history_return"]), "history_worst12": pct(f["history_worst12"], 1),
        "history_status": f["history_status"],
        "div_effect": usd(f["div_effect_ps"]), "value_without_div": usd(f["value_without_div"]),
        "cc5_close": pct(f["cc5_r_close"]), "cc5_adj": pct(f["cc5_r_adj"]), "cc5_cash": usd(f["cc5_cash_ps"]),
        "bull_implied": pct(f["bull_implied"]), "bull_value": usd(f["bull_value"], 0),
        "p1_driver_value": usd(f["p1_driver_value"]), "p1_driver_implied": pct(f["p1_driver_implied"]),
        "ai_value_effect": f"{f['ai_value_effect']:+.2f}", "ai_implied_effect_bp": f"{f['ai_implied_effect_bp']:+.1f}",
        "breakeven_gs2": pct(f["breakeven_gs2_for_mix"]) if f["breakeven_gs2_for_mix"] else "n/a",
        "breakeven_vt": pct(f["breakeven_vt_for_mix"]) if f["breakeven_vt_for_mix"] else "n/a",
        "objective_gap": f"{f['objective_gap_pts']:.2f}", "vt_mu": pct(f["vt_mu"]), "cost_vol": pct(f["cost_vol"], 1),
        "n_runs": str(f["n_robustness_runs"]), "action": j["action"], "verdict": j["verdict"],
        "ai_model": ai.get("model", "not yet called"), "ai_called_at": ai.get("called_at_utc", "not yet called"),
        "ai_value": f"{ai['value']:.1f}%" if ai.get("value") is not None else "n/a",
        "ai_weeks": str(ai.get("weeks", "n/a")),
        "ai_status": ("accepted by all eight guard checks" if ai.get("accepted") else
                      ("REJECTED by the guard: " + "; ".join(ai.get("failed", []))) if ai else "not yet called"),
        "generated": j["generated_utc"],
    }
    extra = SRC / "submission.json"          # video links, access date, final commit (filled at the end)
    if extra.exists():
        t.update({k: str(v) for k, v in json.loads(extra.read_text(encoding="utf-8")).items()})
    lc = ROOT / "output" / "lcir_result.json"
    if lc.exists():
        r = json.loads(lc.read_text(encoding="utf-8"))
        b, a = r["before"], r["after"]
        t.update({"lcir_input": r["input"], "lcir_old": str(r["old_value"]), "lcir_new": str(r["new_value"]),
                  "lcir_units": r["units"], "lcir_commit": r["prediction_commit"][:10],
                  "lcir_committed_at": r["prediction_committed_at"], "lcir_run_at": r["run_at_utc"],
                  "lcir_value_before": usd(b["cost_value_base"]), "lcir_value_after": usd(a["cost_value_base"]),
                  "lcir_ret_before": pct(b["cost_expected_return"]), "lcir_ret_after": pct(a["cost_expected_return"]),
                  "lcir_req_before": pct(b["cost_required_return"]), "lcir_req_after": pct(a["cost_required_return"]),
                  "lcir_w_before": f"{b['cost_weight']:.0%}", "lcir_w_after": f"{a['cost_weight']:.0%}",
                  "lcir_mix_before": mix(b["weights"]), "lcir_mix_after": mix(a["weights"]),
                  "lcir_action_before": b["action"], "lcir_action_after": a["action"],
                  "lcir_status_after": a["status"],
                  "lcir_matches": f"{sum(x['match'] for x in r['reconciliation'])} of {len(r['reconciliation'])}"})
    return t


def render(text: str, t: dict) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: t.get(m.group(1), m.group(0)), text)


def main():
    t = tokens()
    for name, dest in TARGETS.items():
        src = SRC / name
        if src.exists():
            dest.write_text(render(src.read_text(encoding="utf-8"), t), encoding="utf-8")
            left = re.findall(r"\{\{(\w+)\}\}", dest.read_text(encoding="utf-8"))
            print(f"{dest.relative_to(ROOT)}" + (f"  (unfilled: {sorted(set(left))})" if left else ""))


if __name__ == "__main__":
    main()
