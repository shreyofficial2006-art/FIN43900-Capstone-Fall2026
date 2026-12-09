"""
checks.py - the cross-component tests (capstone base requirement 5).

Each test plants one failure at the interface between the corporate and the
investment component and records what the system does with it. They run in the
test suite, in run_analysis.py (output/results.md section 5) and live in the app.

CC1  Contradiction: the allocator's own history says COST returns 18%+ a year;
     the valuation says the price implies about 4%. Which one decides?
CC2  Shared-input failure (corporate event): the $30 special dividend went ex on
     24 Nov; the 30 Nov price excludes it. A bridge that forgets it overstates
     value by about $30 a share - the contract must refuse that handoff.
CC3  Shared-input failure (date): Project 1's valuation (16 Oct, $989.11)
     presented at the 30 Nov review - the contract must refuse it.
CC4  Shared-input failure (units): expected return sent as 4.2 (percent)
     instead of 0.042 - the contract must refuse it.
CC5  Shared-input failure (price basis): COST's November return on unadjusted
     closes vs total-return (Adj Close) prices - the gap must equal the dividend.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date

import pandas as pd

from . import corporate, investment
from .interface import HandoffError, validate_handoff
from .system import AS_OF, DATA, Scenario, load_prices, load_vintages, run_system


def cc1_contradiction(base=None) -> dict:
    base = base or run_system()
    hist = run_system(replace(base.scenario, expected_return_source="history"))
    return {
        "id": "CC1", "name": "Contradiction: COST return from history vs from valuation",
        "history_mu": hist.history_mu, "valuation_mu": base.implied["base"],
        "gap_pts": (hist.history_mu - base.implied["base"]) * 100,
        "history_weights": hist.weights, "history_status": hist.status,
        "history_return": hist.decision.result.exp_return,
        "valuation_weights": base.weights, "valuation_status": base.status,
        "valuation_return": base.decision.result.exp_return,
        "detected": abs(hist.history_mu - base.implied["base"]) > 0.05,
        "result": (f"History ({hist.history_mu:.2%}) would put {hist.cost_weight:.0%} in COST and report the "
                   f"6.5% objective as MET ({hist.decision.result.exp_return:.2%}, {hist.status}). The valuation "
                   f"({base.implied['base']:.2%}) keeps COST at {base.cost_weight:.0%} ({base.status}). "
                   f"The system uses the valuation and flags the {abs(hist.history_mu - base.implied['base']) * 100:.1f}"
                   f"-point gap."),
    }


def cc2_special_dividend(base=None) -> dict:
    base = base or run_system()
    nodiv = run_system(replace(base.scenario, deduct_special_dividend=False))
    diff = nodiv.valuations["base"].price - base.valuations["base"].price
    refused = not nodiv.contract_ok
    return {"id": "CC2", "name": "Shared input: special dividend between balance sheet and price",
            "value_with": base.valuations["base"].price, "value_without": nodiv.valuations["base"].price,
            "diff_ps": diff, "refused": refused, "detected": refused and 29 < diff < 31,
            "result": (f"Forgetting the dividend overstates the base value by ${diff:,.2f} a share "
                       f"(${base.valuations['base'].price:,.2f} -> ${nodiv.valuations['base'].price:,.2f}); "
                       f"the contract {'REFUSES' if refused else 'ACCEPTS (bug)'} that handoff.")}


def cc3_stale_valuation(base=None) -> dict:
    base = base or run_system()
    d = corporate.load_p1_inputs()
    m = corporate.Market.project1(d)
    v = corporate.value(d, {}, m)
    stale = replace(base.handoff, as_of=m.valuation_date, price=m.price, dcf_value_base=v.price,
                    expected_return=corporate.implied_cost_of_equity(d, {}, m))
    stale = replace(stale, expected_low=min(stale.expected_low, stale.expected_return),
                    expected_high=max(stale.expected_high, stale.expected_return),
                    dcf_value_low=min(stale.dcf_value_low, v.price), dcf_value_high=max(stale.dcf_value_high, v.price))
    try:
        validate_handoff(stale, AS_OF, base.price)
        refused, why = False, "accepted (bug)"
    except HandoffError as e:
        refused, why = True, str(e)
    return {"id": "CC3", "name": "Shared input: stale valuation date and price (Project 1, 16 Oct)",
            "detected": refused, "result": f"Project 1's handoff ($989.11, 16 Oct) at the 30 Nov review: {why}"}


def cc4_units(base=None) -> dict:
    base = base or run_system()
    bad = replace(base.handoff, expected_return=base.handoff.expected_return * 100,
                  expected_high=base.handoff.expected_high * 100, expected_low=base.handoff.expected_low * 100)
    try:
        validate_handoff(bad, AS_OF, base.price)
        refused, why = False, "accepted (bug)"
    except HandoffError as e:
        refused, why = True, str(e)
    return {"id": "CC4", "name": "Shared input: percent sent where a decimal is expected",
            "detected": refused,
            "result": f"Expected return {bad.expected_return:.2f} (should be {base.handoff.expected_return:.4f}): {why}"}


def cc5_price_basis() -> dict:
    t = pd.read_csv(DATA / "cost_close_vs_adjclose.csv", index_col=0)
    nov, oct_ = t.loc["2026-11-30"], t.loc["2026-10-30"]
    r_close = nov["COST_close"] / oct_["COST_close"] - 1
    r_adj = nov["COST_adjclose"] / oct_["COST_adjclose"] - 1
    implied_div = (1 + r_adj) * oct_["COST_close"] - nov["COST_close"]   # cash paid per share in Nov
    return {"id": "CC5", "name": "Shared input: price basis (close vs total return) in a special-dividend month",
            "r_close": r_close, "r_adj": r_adj, "gap_pts": (r_adj - r_close) * 100,
            "implied_cash_ps": implied_div, "detected": 29 < implied_div < 31.5,
            "result": (f"November 2026 COST return: {r_close:.2%} on closes vs {r_adj:.2%} total return; the "
                       f"{(r_adj - r_close) * 100:.1f}-point gap is ${implied_div:,.2f} a share of cash, i.e. the "
                       f"$30 special dividend. The allocator uses total returns; the valuation uses the ex-dividend "
                       f"close with the dividend deducted - one event, booked once on each side.")}


def all_checks(base=None) -> list[dict]:
    base = base or run_system()
    return [cc1_contradiction(base), cc2_special_dividend(base), cc3_stale_valuation(base),
            cc4_units(base), cc5_price_basis()]
