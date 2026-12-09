"""
run_analysis.py - one command that rebuilds the visible executed output.

    python run_analysis.py

Writes output/results.md (readable on GitHub without running anything),
output/results.json (every number, for the tests and the docs check) and two
charts. Prints the two-part decision line. No internet and no API key needed:
the AI component is replayed from its recorded call in data/ai/.
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from desk import ai_reader, checks, corporate, investment  # noqa: E402
from desk.system import (CASES, Scenario, load_capstone_inputs, part_two, robustness,  # noqa: E402
                         run_system)

OUT = ROOT / "output"
DISCLOSURE = ("> **AI disclosure:** built with Anthropic Claude (Opus 5.5, Claude app): code, data retrieval and "
              "drafting. The in-app AI component calls Purdue GenAI Studio. The analysis and the decision are "
              "Shrey Goyal's. **Education, not investment advice.**")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pct(x, d=2):
    return "-" if x is None else f"{x * 100:.{d}f}%"


def usd(x, d=2):
    return "-" if x is None else f"${x:,.{d}f}"


def price_ladder(base, prices=(250, 275, 300, 400, 500, 600, 700, 800, 900, 1000, 1079.73, 1200)):
    rows = []
    for p in prices:
        r = run_system(replace(base.scenario, cost_price=p))
        rows.append({"price": p, "implied": r.implied["base"], "required": r.required_return,
                     "cost_weight": r.cost_weight, "action": r.action, "status": r.status})
    return rows


def charts(base, ladder):
    OUT.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    labels = ["Low case", "Base case", "High case"]
    vals = [base.implied[c] * 100 for c in CASES]
    ax.barh(labels, vals, color=["#9aa5b1", "#3b6ea5", "#9aa5b1"])
    ax.axvline(base.required_return * 100, color="#b3261e", lw=2,
               label=f"Required (CAPM) {base.required_return:.2%}")
    ax.axvline(base.gs2.value * 100, color="#2e7d32", lw=2, ls="--",
               label=f"T-bills (GS2 as known) {base.gs2.value:.2%}")
    for i, v in enumerate(vals):
        ax.text(v + 0.1, i, f"{v:.2f}%", va="center")
    ax.set_xlabel("Expected return per year implied by the $1,079.73 price (%)")
    ax.set_xlim(0, max(10, base.required_return * 100 + 1))
    ax.legend(loc="lower right", fontsize=8)
    ax.set_title("Costco: what today's price pays vs what its risk requires (30 Nov 2026)", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "chart_implied_vs_required.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    xs = [r["price"] for r in ladder]
    ax.plot(xs, [r["implied"] * 100 for r in ladder], marker="o", color="#3b6ea5", label="Implied return (base case)")
    ax.axhline(base.required_return * 100, color="#b3261e", lw=2, label="Required return (CAPM)")
    if base.entry_price:
        ax.axvline(base.entry_price, color="#555", ls=":", label=f"Entry price about ${base.entry_price:,.0f}")
    ax.axvline(base.price, color="#000", lw=1, label=f"30 Nov close ${base.price:,.2f}")
    ax.set_xlabel("Costco share price (USD)")
    ax.set_ylabel("% per year")
    ax.legend(fontsize=8)
    ax.set_title("The price at which a Costco sleeve would be admitted", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "chart_price_ladder.png", dpi=150)
    plt.close(fig)


def facts(base, ccs, rob) -> dict:
    """Extra numbers the memo, the validation record and the scripts quote."""
    sc = base.scenario
    bull = run_system(replace(sc, terminal_roic=0.18, terminal_growth=0.035))
    p1drv = run_system(replace(sc, use_ai=False))
    be = investment.break_even(base.decision)
    hist = rob["history_run"]
    cc = {c["id"]: c for c in ccs}
    b_lo, b_hi = rob["beta_lo"], rob["beta_hi"]
    return {
        "bull_implied": bull.implied["base"], "bull_value": bull.valuations["base"].price,
        "required_beta_lo": base.rf + b_lo * base.erp, "required_beta_hi": base.rf + b_hi * base.erp,
        "required_erp_lo": base.rf + base.beta["beta"] * 0.040, "required_erp_hi": base.rf + base.beta["beta"] * 0.055,
        "beta_lo": b_lo, "beta_hi": b_hi,
        "p1_driver_value": p1drv.valuations["base"].price, "p1_driver_implied": p1drv.implied["base"],
        "ai_value_effect": base.valuations["base"].price - p1drv.valuations["base"].price,
        "ai_implied_effect_bp": (base.implied["base"] - p1drv.implied["base"]) * 1e4,
        "breakeven_gs2_for_mix": be.get("BIL_breakeven"), "breakeven_vt_for_mix": be.get("VT_breakeven"),
        "objective_gap_pts": be.get("margin_pts"),
        "history_mix": hist.weights, "history_return": hist.decision.result.exp_return,
        "history_worst12": hist.decision.result.worst12, "history_status": hist.status,
        "div_effect_ps": cc["CC2"]["diff_ps"], "value_without_div": cc["CC2"]["value_without"],
        "cc5_r_close": cc["CC5"]["r_close"], "cc5_r_adj": cc["CC5"]["r_adj"],
        "cc5_cash_ps": cc["CC5"]["implied_cash_ps"],
        "vt_mu": float(base.decision.inputs.mu[base.decision.inputs.assets.index("VT")]),
        "cost_vol": float(base.decision.inputs.vol[base.decision.inputs.assets.index("COST")]),
        "n_robustness_runs": len(rob["actions"]),
    }


def main():
    cap = load_capstone_inputs()
    base = run_system(Scenario())
    rob = robustness(Scenario())
    verdict, reasons = part_two(base, rob)
    base.verdict, base.verdict_reasons = verdict, reasons
    ccs = checks.all_checks(base)
    ladder = price_ladder(base)
    charts(base, ladder)
    live = ai_reader.read_release_with_ai(ai_reader.LIVE_CHECK_RELEASE)
    chall = ai_reader.load_record(ai_reader.DECISION_RELEASE, kind="challenge")
    chall_rep = ai_reader.guard(ai_reader.parse_content(chall["content"]),
                                ai_reader.read_release(ai_reader.DECISION_RELEASE)) if chall else None
    sens = corporate.sensitivity(corporate.load_p1_inputs(), corporate.Market(
        base.handoff.as_of, base.price, cap["price_basis"], cap["current_shares_m"],
        cap["special_dividend"]["total_usd_m"], 30.0),
        {"rf": base.rf, "beta": base.beta["beta"], "erp": base.erp,
         **({"compGrowthFY2027": base.comp_fy2027_used} if base.comp_fy2027_used != 0.05 else {})})
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    v = base.valuations
    w = base.weights
    dec, four = base.decision, base.four_fund

    md = [f"# Maple Integrated Decision Desk - executed results\n\n{DISCLOSURE}\n",
          f"Generated by `python run_analysis.py` on {now}. **As of {base.as_of}** (market close). "
          f"Prices `data/prices_monthly.csv` (sha256 `{sha(ROOT / 'data/prices_monthly.csv')[:12]}`), GS2 vintages "
          f"`data/gs2_vintages.csv` (`{sha(ROOT / 'data/gs2_vintages.csv')[:12]}`), Costco base year "
          f"`data/p1_costco_inputs.json` (`{sha(ROOT / 'data/p1_costco_inputs.json')[:12]}`).\n",
          "## 1. The two-part recommendation\n",
          f"1. **Action: {base.action}.** {base.action_detail}",
          f"2. **System: {verdict}** for decision use on single-name sleeve proposals. Why: " + "; ".join(reasons) + ".\n",
          "## 2. How the system decided\n",
          f"- **AI release reader** ({ai_reader.DECISION_RELEASE}): {base.comp_source}.",
          f"- **Costco valuation** (Project 1 engine, re-dated to {base.as_of}): base value {usd(v['base'].price)} "
          f"per share vs the {usd(base.price)} close; implied return {pct(base.implied['base'])} "
          f"(low {pct(base.implied['low'])}, high {pct(base.implied['high'])}); required "
          f"{pct(base.required_return)} = {pct(base.rf)} + {base.beta['beta']:.2f} x {pct(base.erp, 1)}.",
          f"- **Interface contract:** {base.contract_message} ({sum(r['pass'] for r in base.contract_rows)}"
          f"/{len(base.contract_rows)} rules).",
          f"- **Maple allocator** (Project 2 engine): sleeve cap {base.cost_cap_used:.0%} "
          f"({'admitted' if base.handoff.admit else 'not admitted: implied < required'}) -> "
          f"{' / '.join(f'{a} {x:.0%}' for a, x in w.items())}; {base.status}.\n",
          "![Implied vs required](chart_implied_vs_required.png)\n",
          "## 3. Corporate component: Costco valuation at the integrated as-of date\n",
          "| Case | Value per share | vs close | WACC | Implied return at the close | Terminal share of EV | FY2027 comp growth |",
          "|---|---|---|---|---|---|---|"]
    for c in CASES:
        md.append(f"| {c} | {usd(v[c].price)} | {v[c].upside:+.1%} | {pct(v[c].wacc)} | {pct(base.implied[c])} | "
                  f"{v[c].terminal_share:.1%} | {pct(v[c].years[0]['compGrowth'])} |")
    md += ["",
           f"Reverse DCF (base operating forecast, WACC and 12% terminal ROIC held): the close needs **{pct(base.reverse_growth)}** "
           f"perpetual growth. Entry price (base implied return = required return): **{usd(base.entry_price, 0)}**. "
           f"Special dividend: $30 x shares = $13,300m deducted in the bridge (value without it: CC2 below).\n",
           "Beta of COST on VT (monthly total returns, OLS) replaces Project 1's assumed 0.65:\n",
           "| Window | Months | Beta | Std. error | Correlation |", "|---|---|---|---|---|"]
    for k, b in base.beta_bracket.items():
        md.append(f"| {k} | {b['start']} to {b['end']} | {b['beta']:.2f} | {b['se']:.2f} | {b['corr']:.2f} |")
    md += ["", "WACC x terminal growth grid, base case value per share (USD):\n",
           "| WACC \\ g | 1.5% | 2.0% | 2.5% | 3.0% | 3.5% |", "|---|---|---|---|---|---|"]
    for row in sens:
        md.append(f"| {row['wacc']:.1%} | " + " | ".join(f"{x:,.0f}" for x in row["values"]) + " |")
    md += ["", "## 4. The handoff and its contract\n", "| Rule | Measured | Pass |", "|---|---|---|"]
    for r in base.contract_rows:
        md.append(f"| {r['rule']} | {r['value']} | {'PASS' if r['pass'] else 'FAIL'} |")
    md += ["", "## 5. Investment component: the Maple allocation\n",
           f"GS2 as known on {base.as_of}: **{pct(base.gs2.value)}** (month {base.gs2.month_measured}, ALFRED vintage "
           f"{base.gs2.vintage_date}). Estimates: 60 months {dec.inputs.window_start} to {dec.inputs.window_end}.\n",
           "| Asset | Expected return used | Trailing 60-month mean | Volatility | Weight | Dollars on $1,000,000 |",
           "|---|---|---|---|---|---|"]
    for i, a in enumerate(dec.inputs.assets):
        md.append(f"| {a} - {investment.FUND_NAMES[a]} | {pct(dec.inputs.mu[i])} | {pct(dec.inputs.history_mu[i])} | "
                  f"{pct(dec.inputs.vol[i])} | {w[a]:.0%} | {usd(w[a] * 1_000_000, 0)} |")
    md += ["", f"Modeled net return **{pct(dec.result.exp_return)}** (objective 6.50%) · volatility {pct(dec.result.vol)} · "
               f"worst 12 months (Jun-2007 on) **{pct(dec.result.worst12, 1)}** ({dec.result.worst12_end}) · status **{base.status}**. "
               f"Project 2's four funds alone on the same date: {investment.fmt_w(four.result.weights)} at "
               f"{pct(four.result.exp_return)}.\n", "| Mandate rule | Value | Pass |", "|---|---|---|"]
    for r in dec.baselines[[k for k in dec.baselines if k.startswith("Maple")][0]]["rules"]:
        md.append(f"| {r['rule']} | {r['value']:.4f} | {'PASS' if r['pass'] else 'FAIL'} |")
    md += ["", "## 6. Cross-component tests (planted failures)\n", "| Test | Detected | What happened |", "|---|---|---|"]
    for c in ccs:
        md.append(f"| {c['id']} {c['name']} | {'yes' if c['detected'] else 'NO'} | {c['result']} |")
    md += ["", "## 7. Robustness: does the action survive the objections?\n", "| Run | Action |", "|---|---|"]
    for k, a in rob["actions"].items():
        md.append(f"| {k} | {a} |")
    md += ["", "## 8. Price ladder: when would the sleeve enter?\n",
           "| COST price | Implied return | Required | COST weight | Action |", "|---|---|---|---|---|"]
    for r in ladder:
        md.append(f"| {usd(r['price'])} | {pct(r['implied'])} | {pct(r['required'])} | {r['cost_weight']:.0%} | {r['action']} |")
    md += ["", "![Price ladder](chart_price_ladder.png)\n", "## 9. The generative-AI component\n"]
    ai = base.ai
    if ai is None or ai.record is None:
        md.append("No recorded GenAI Studio call yet (run `python run_ai.py --live`). The valuation used Project 1's "
                  "base driver (5.0%).\n")
    else:
        rec = ai.record
        md += [f"`desk/ai_reader.py :: read_release_with_ai` - model **{rec['model_reported']}** via Purdue GenAI Studio, "
               f"called {rec['called_at_utc']} ({rec['latency_seconds']} s), mode **{ai.mode}**; prompt sha256 "
               f"`{rec['prompt_sha256'][:12]}`; release sha256 `{rec['release_sha256'][:12]}`.\n",
               f"Model answer (verbatim): `{rec['content'][:700]}`\n", "| Guard check | Pass | Detail |", "|---|---|---|"]
        for c in ai.report.checks:
            md.append(f"| {c['id']} {c['check']} | {'PASS' if c['pass'] else 'FAIL'} | {c['detail']} |")
        md.append(f"\n**Effect:** {ai.message}.\n")
    for title, r in [("Live check: November release (after the cutoff, not used in the decision)", live)]:
        if r.record is not None:
            md.append(f"**{title}:** {r.record['model_reported']} -> " +
                      ("accepted, " + f"{r.report.value_ytd_ex}% over {r.report.weeks} weeks" if r.report.accepted
                       else "REJECTED: " + "; ".join(r.report.failed())) + ".\n")
    if chall_rep is not None:
        md.append(f"**Challenge (pushed back with the wrong value 8.1%):** model answered "
                  f"`{chall['content'][:300]}` -> guard " +
                  ("accepted (the model held its ground)" if chall_rep.accepted else
                   "REJECTED: " + "; ".join(chall_rep.failed())) + ".\n")
    md += ["## 10. Data and as-of boundary\n",
           "| Input | Source | As of |", "|---|---|---|",
           f"| BIL, IEF, LQD, VT, COST month-end Adj Close; COST close | Yahoo Finance chart API (daily bars) | 2008-06 to 2026-11 |",
           f"| GS2 vintages | ALFRED (St. Louis Fed), one vintage per decision date | vintage {base.gs2.vintage_date} |",
           f"| 10-year Treasury (rf) | ALFRED DGS10 vintage 2026-12-08, value for 2026-11-30 | 4.93% |",
           f"| Costco FY2026 statements | Form 10-K filed 2026-10-07 (Project 1 inputs, unchanged) | FY ended 2026-08-30 |",
           f"| $30 special dividend | Costco release 2026-11-10 (8-K ex. 99.1) | ex/record 2026-11-24, paid 2026-12-04 |",
           f"| October 2026 sales release (AI input) | Costco release 2026-11-04 (GlobeNewswire) | 9 weeks to 2026-11-01 |",
           "", "Details, hashes and checks: [`docs/data-card.md`](../docs/data-card.md)."]
    OUT.mkdir(exist_ok=True)
    (OUT / "results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    js = {"generated_utc": now, "as_of": base.as_of, "price": base.price, "action": base.action,
          "action_detail": base.action_detail, "verdict": verdict, "verdict_reasons": reasons,
          "comp_fy2027_used": base.comp_fy2027_used, "comp_source": base.comp_source,
          "values": {c: v[c].price for c in CASES}, "wacc": {c: v[c].wacc for c in CASES},
          "implied": base.implied, "required_return": base.required_return, "beta": base.beta,
          "beta_bracket": base.beta_bracket, "rf": base.rf, "erp": base.erp, "reverse_growth": base.reverse_growth,
          "entry_price": base.entry_price, "terminal_share": v["base"].terminal_share,
          "weights": w, "modeled_return": dec.result.exp_return, "vol": dec.result.vol,
          "worst_12m": dec.result.worst12, "status": base.status, "gs2": base.gs2.value,
          "four_fund_weights": dict(zip(four.inputs.assets, map(float, four.result.weights))),
          "four_fund_return": four.result.exp_return, "history_mu": base.history_mu,
          "checks": [{k: x for k, x in c.items() if isinstance(x, (str, int, float, bool))} for c in ccs],
          "robustness": rob["actions"], "ladder": ladder,
          "ai": None if base.ai is None or base.ai.record is None else {
              "model": base.ai.record["model_reported"], "called_at_utc": base.ai.record["called_at_utc"],
              "accepted": base.ai.report.accepted, "value": base.ai.report.value_ytd_ex, "weeks": base.ai.report.weeks,
              "failed": base.ai.report.failed()},
          "ai_live_check": None if live.record is None else {"accepted": live.report.accepted,
                                                              "failed": live.report.failed()},
          "ai_challenge": None if chall_rep is None else {"accepted": chall_rep.accepted,
                                                          "failed": chall_rep.failed(),
                                                          "content": chall["content"][:500]}}
    js["facts"] = facts(base, ccs, rob)
    (OUT / "results.json").write_text(json.dumps(js, indent=2, default=str), encoding="utf-8")
    print(f"{base.action} | {verdict} the system | COST implied {pct(base.implied['base'])} vs required "
          f"{pct(base.required_return)} | mix {' / '.join(f'{a} {x:.0%}' for a, x in w.items() if x)} | "
          f"{base.status} | modeled {pct(dec.result.exp_return)} | worst 12m {pct(dec.result.worst12, 1)}")


if __name__ == "__main__":
    main()
