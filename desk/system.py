"""
system.py - runs the integrated system end to end and makes the two-part call.

    AI release reader (guarded) --FY2027 comp growth--> Costco valuation (corporate)
    Costco valuation --ValuationHandoff (expected return, required return, as-of,
                       price, events)--> interface contract --> Maple allocator
    Maple allocator --> allocation, mandate checks --> two-part recommendation

Every number the app, the report and the Locked Changed-Input Record show comes
from run_system(). Nothing here re-implements finance: it calls corporate.py,
investment.py, interface.py and ai_reader.py.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import ai_reader, corporate, investment
from .interface import ValuationHandoff, HandoffError, evaluate_handoff, validate_handoff

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CAPSTONE_INPUTS = DATA / "capstone_inputs.json"
AS_OF = date(2026, 11, 30)
CASES = ("low", "base", "high")
BETA_WINDOWS = {"36 months": 36, "60 months (base)": 60, "120 months": 120, "All history": None}


def load_capstone_inputs() -> dict:
    return json.loads(CAPSTONE_INPUTS.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Scenario:
    """Every input a user or the changed-input record can move. None = the frozen base."""
    label: str = "Base"
    cost_price: float | None = None          # USD per share on the as-of date
    comp_fy2027: float | None = None         # decimal; None = AI reader (guarded) or fallback
    use_ai: bool = True
    terminal_growth: float | None = None     # decimal
    terminal_roic: float | None = None       # decimal
    beta: float | None = None                # None = 60-month estimate vs VT
    erp: float | None = None                 # decimal
    loss_limit: float | None = -0.15         # decimal; None = no loss limit
    cost_cap: float = 0.10                   # policy cap for the sleeve
    expected_return_source: str = "valuation"   # "valuation" (system) | "history" (test only)
    deduct_special_dividend: bool = True


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def load_prices() -> pd.DataFrame:
    return investment.load_prices(DATA / "prices_monthly.csv")


def load_vintages() -> pd.DataFrame:
    return investment.load_gs2_vintages(DATA / "gs2_vintages.csv")


def scenario_price(sc: Scenario, prices: pd.DataFrame) -> float:
    """The COST price both components use. A price override is a valuation what-if:
    the valuation and the allocator's reference price both take the new price, while
    risk estimates (beta, volatility, correlations, the loss screen) stay on the
    actual return history - a hypothetical price is not a realised crash month."""
    return float(sc.cost_price) if sc.cost_price is not None else float(prices["COST"].iloc[-1])


def estimate_beta(prices: pd.DataFrame, as_of: date = AS_OF, months: int | None = 60,
                  asset: str = "COST", market: str = "VT") -> dict:
    r = investment.monthly_returns(prices)
    r = r[r.index <= pd.Timestamp(as_of)]
    w = r if months is None else r.iloc[-months:]
    x, y = w[market].to_numpy(), w[asset].to_numpy()
    b = float(np.cov(y, x, ddof=1)[0, 1] / np.var(x, ddof=1))
    resid = y - (y.mean() - b * x.mean()) - b * x
    se = float(math.sqrt((resid @ resid) / (len(x) - 2) / np.sum((x - x.mean()) ** 2)))
    return {"beta": b, "se": se, "months": len(w), "start": w.index[0].strftime("%Y-%m"),
            "end": w.index[-1].strftime("%Y-%m"), "corr": float(np.corrcoef(x, y)[0, 1])}


# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------
@dataclass
class SystemResult:
    scenario: Scenario
    as_of: str
    price: float
    ai: ai_reader.Reading | None
    comp_fy2027_used: float
    comp_source: str
    beta: dict
    beta_bracket: dict
    rf: float
    erp: float
    required_return: float
    valuations: dict                 # case -> corporate.Valuation
    implied: dict                    # case -> implied cost of equity (decimal)
    reverse_growth: float
    entry_price: float | None
    handoff: ValuationHandoff
    contract_rows: list
    contract_ok: bool
    contract_message: str
    history_mu: float
    cost_mu_used: float | None
    cost_cap_used: float
    decision: investment.Decision    # with COST in the universe
    four_fund: investment.Decision   # Project 2's universe on the same date
    status: str                      # allocator ladder: ALLOCATE / PILOT ... / REJECT
    status_reason: str
    action: str                      # part 1 headline
    action_detail: str
    verdict: str                     # part 2: APPROVE / REVISE / DEFER / REJECT
    verdict_reasons: list = field(default_factory=list)
    gs2: investment.Signal | None = None

    @property
    def weights(self) -> dict:
        w = self.decision.result.weights
        return {a: float(w[i]) for i, a in enumerate(self.decision.inputs.assets)}

    @property
    def cost_weight(self) -> float:
        return self.weights.get("COST", 0.0)


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------
def _fy27_comp(sc: Scenario, case_comp: float, ai_weeks: int | None, ai_value: float | None) -> float | None:
    """FY2027 comparable growth for one operating case.
    Override -> the override. AI accepted -> the weeks already reported at the AI-read
    figure (a fact in every case) and the rest of the year at the case's own growth.
    Otherwise None: Project 1's case growth applies to FY2027 as to later years."""
    if sc.comp_fy2027 is not None:
        return sc.comp_fy2027
    if ai_weeks is None or ai_value is None:
        return None
    n = ai_reader.WEEKS_IN_YEAR
    return (ai_weeks * ai_value + (n - ai_weeks) * case_comp) / n


def _corporate_change(sc: Scenario, base_change: dict, case: str, d: dict,
                      ai_weeks: int | None, ai_value: float | None) -> dict:
    ch = {**d["cases"][case], **base_change}
    if sc.terminal_growth is not None:
        ch["terminalGrowth"] = sc.terminal_growth
    if sc.terminal_roic is not None:
        ch["terminalROIC"] = sc.terminal_roic
    case_comp = d["cases"][case].get("compGrowth", d["defaults"]["compGrowth"])
    comp = _fy27_comp(sc, case_comp, ai_weeks, ai_value)
    if comp is not None:
        ch["compGrowthFY2027"] = comp
    return ch


def run_system(sc: Scenario = Scenario(), prices: pd.DataFrame | None = None,
               vintages: pd.DataFrame | None = None, ai_live: bool = False) -> SystemResult:
    cap_in = load_capstone_inputs()
    d = corporate.load_p1_inputs()
    prices = load_prices() if prices is None else prices
    vintages = load_vintages() if vintages is None else vintages
    as_of = date.fromisoformat(cap_in["as_of"])
    price = scenario_price(sc, prices)
    if prices.index[-1].date() != as_of:
        raise investment.DataGateError(f"price file ends {prices.index[-1].date()}, as-of is {as_of}")

    # 1. AI release reader -> FY2027 comparable growth (guarded) -----------------
    reading, ai_weeks, ai_value = None, None, None
    if sc.comp_fy2027 is not None:
        comp_source = f"scenario override: FY2027 comparable growth {sc.comp_fy2027:.2%}"
    elif sc.use_ai:
        reading = ai_reader.read_release_with_ai(live=ai_live)
        comp_source = reading.message
        if reading.report is not None and reading.report.accepted:
            ai_weeks, ai_value = reading.report.weeks, reading.report.value_ytd_ex / 100
    else:
        comp_source = "AI reader switched off: Project 1 base driver (5.0%) used"

    # 2. Corporate component at the integrated as-of date ----------------------
    beta_est = estimate_beta(prices, as_of, 60)
    bracket = {k: estimate_beta(prices, as_of, m) for k, m in BETA_WINDOWS.items()}
    beta = sc.beta if sc.beta is not None else beta_est["beta"]
    erp = sc.erp if sc.erp is not None else cap_in["erp"]
    rf = cap_in["rf_10y"]
    base_change = {"rf": rf, "beta": beta, "erp": erp}
    div = cap_in["special_dividend"]
    market = corporate.Market(as_of, price, cap_in["price_basis"], cap_in["current_shares_m"],
                              special_dividend_total=div["total_usd_m"] if sc.deduct_special_dividend else 0.0,
                              special_dividend_ps=div["per_share"])
    vals, implied = {}, {}
    for case in CASES:
        ch = _corporate_change(sc, base_change, case, d, ai_weeks, ai_value)
        vals[case] = corporate.value(d, ch, market)
        implied[case] = corporate.implied_cost_of_equity(d, ch, market)
    base_ch = _corporate_change(sc, base_change, "base", d, ai_weeks, ai_value)
    comp_used = vals["base"].years[0]["compGrowth"]
    rev_g = corporate.reverse_growth(d, market, base_ch)
    required = rf + beta * erp
    entry = entry_price(d, base_ch, market, required)

    # 3. Handoff through the interface contract --------------------------------
    h = ValuationHandoff(
        ticker="COST", entity="Costco Wholesale Corporation", currency="USD", as_of=as_of,
        price=price, price_basis=cap_in["price_basis"],
        dcf_value_low=vals["low"].price, dcf_value_base=vals["base"].price, dcf_value_high=vals["high"].price,
        expected_return=implied["base"], expected_low=implied["low"], expected_high=implied["high"],
        required_return=required, beta=beta, rf=rf, erp=erp,
        special_dividend_ps=div["per_share"], special_dividend_deducted=sc.deduct_special_dividend,
        events=tuple((e["date"], e["event"]) for e in cap_in["events"]),
        source="desk/corporate.py (Project 1 engine, re-dated)")
    rows = evaluate_handoff(h, review_date=prices.index[-1].date(), allocator_price=price)
    ok = all(r["pass"] for r in rows)
    msg = "handoff accepted" if ok else "handoff REFUSED: " + "; ".join(r["rule"] for r in rows if not r["pass"])

    # 4. Investment component --------------------------------------------------
    hist_mu = float(investment.monthly_returns(prices)["COST"].iloc[-60:].mean() * 12)
    if sc.expected_return_source == "history":
        cost_mu, cap = hist_mu, sc.cost_cap
    elif not ok:
        cost_mu, cap = None, 0.0
    else:
        cost_mu = implied["base"]
        cap = sc.cost_cap if h.admit else 0.0
    mandate = replace(investment.MAPLE, loss_limit=sc.loss_limit, max_weight=(("COST", cap),))
    override = {"COST": cost_mu} if cost_mu is not None else {"COST": 0.0}
    dec = investment.decide(prices, vintages, pd.Timestamp(as_of), mandate, mu_override=override)
    four = investment.decide(prices[investment.TICKERS], vintages, pd.Timestamp(as_of),
                             replace(investment.MAPLE, loss_limit=sc.loss_limit, max_weight=()))
    spread = window_spread(prices, vintages, as_of, mandate, override)
    status, status_reason = investment.recommendation(dec, spread)

    res = SystemResult(sc, as_of.isoformat(), price, reading, comp_used, comp_source, beta_est, bracket,
                       rf, erp, required, vals, implied, rev_g, entry, h, rows, ok, msg, hist_mu, cost_mu,
                       cap, dec, four, status, status_reason, "", "", "", [], dec.inputs.signal)
    res.action, res.action_detail = part_one(res)
    return res


def window_spread(prices, vintages, as_of, mandate, override) -> float:
    """Project 2's stability rule with the same COST override in every window:
    the largest weight move (points) across the 36/60/120-month and all-history windows."""
    ws = []
    for m in investment.WINDOWS.values():
        try:
            d = investment.decide(prices, vintages, pd.Timestamp(as_of), mandate, m, mu_override=override)
        except investment.DataGateError:
            continue
        if d.result.weights is not None:
            ws.append(d.result.weights)
    return max((float(np.max(np.abs(a - b))) * 100 for i, a in enumerate(ws) for b in ws[i + 1:]), default=0.0)


def entry_price(d: dict, change: dict, market: corporate.Market, required: float) -> float | None:
    """Highest price at which the base case's implied return still covers the
    required return (the price at which the sleeve would be admitted)."""
    f = lambda p: corporate.implied_cost_of_equity(d, change, replace(market, price=p)) - required
    lo, hi = 20.0, 5000.0
    try:
        if f(lo) < 0 or f(hi) > 0:
            return None
    except corporate.ValuationError:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) >= 0:
            lo = mid
        else:
            hi = mid
    return lo


# ---------------------------------------------------------------------------
# The two-part recommendation
# ---------------------------------------------------------------------------
def _mix(res: SystemResult) -> str:
    return " / ".join(f"{a} {w * 100:.0f}%" for a, w in res.weights.items() if w > 0)


def part_one(res: SystemResult) -> tuple[str, str]:
    h, w = res.handoff, res.cost_weight
    if not res.contract_ok:
        return ("EVIDENCE INSUFFICIENT - no Costco sleeve",
                f"The valuation could not cross the interface ({res.contract_message}). Hold {_mix(res)}.")
    if res.scenario.expected_return_source == "history":
        return (f"(test) history-based estimate -> COST {w:.0%}", f"Mix {_mix(res)}")
    if not h.admit:
        entry = f"${res.entry_price:,.0f}" if res.entry_price else "n/a"
        return ("DO NOT ADD a Costco sleeve",
                f"At ${res.price:,.2f} Costco's price implies {h.expected_return:.2%} a year on our base cash "
                f"flows (range {h.expected_low:.2%}-{h.expected_high:.2%}), below the {h.required_return:.2%} "
                f"its market risk requires. Hold {_mix(res)} ({res.status}). Re-open below about {entry}.")
    if w > 0:
        return (f"ADD a Costco sleeve of {w:.0%} (${w * 1_000_000:,.0f})",
                f"Implied {h.expected_return:.2%} >= required {h.required_return:.2%}; mix {_mix(res)} ({res.status}).")
    return ("Costco admitted but not selected",
            f"Implied {h.expected_return:.2%} >= required {h.required_return:.2%}, but no mix improves with it. "
            f"Hold {_mix(res)} ({res.status}).")


def part_two(base: SystemResult, robustness: dict) -> tuple[str, list[str]]:
    """APPROVE / REVISE / DEFER / REJECT the system for decision use, with reasons."""
    reasons = []
    if not base.contract_ok:
        return "REJECT", ["the base run's own handoff fails the interface contract"]
    actions = robustness["actions"]
    if len(set(actions.values())) > 1:
        return "DEFER", [f"the action changes across corporate cases or brackets: {actions}"]
    if base.ai is not None and base.ai.report is not None and not base.ai.report.accepted:
        reasons.append("the AI reading was rejected by its guard; the fallback driver was used")
    if not robustness["contradiction_detected"]:
        return "REVISE", ["the history-vs-valuation contradiction was not detected"]
    reasons += [
        f"the action ({base.action}) holds in all {len(actions)} robustness runs "
        f"(three operating cases, beta {robustness['beta_lo']:.2f}-{robustness['beta_hi']:.2f}, ERP 4.0-5.5%, "
        f"terminal ROIC up to 18% with 3.5% growth)",
        "every interface rule passes and each planted interface failure is refused",
        "the AI output only moves FY2027 growth, behind a guard with a fallback",
    ]
    return "APPROVE", reasons


def robustness(sc: Scenario = Scenario(), prices=None, vintages=None) -> dict:
    """The base action under the alternatives a committee member would raise."""
    prices = load_prices() if prices is None else prices
    vintages = load_vintages() if vintages is None else vintages
    bracket = [estimate_beta(prices, AS_OF, m)["beta"] for m in BETA_WINDOWS.values()]
    runs = {
        "base": sc,
        "beta low": replace(sc, beta=min(bracket)), "beta high": replace(sc, beta=max(bracket)),
        "ERP 4.0%": replace(sc, erp=0.040), "ERP 5.5%": replace(sc, erp=0.055),
        "bull terminal (ROIC 18%, g 3.5%)": replace(sc, terminal_roic=0.18, terminal_growth=0.035),
        "AI reader off (P1 driver)": replace(sc, use_ai=False),
    }
    actions, admit_by_case = {}, {}
    for k, s in runs.items():
        r = run_system(s, prices, vintages)
        actions[k] = r.action
        if k == "base":
            admit_by_case = {c: r.implied[c] >= r.required_return for c in CASES}
            base = r
    for c in CASES:
        actions[f"{c} case admits?"] = "DO NOT ADD a Costco sleeve" if not admit_by_case[c] else "admit"
    hist = run_system(replace(sc, expected_return_source="history"), prices, vintages)
    contradiction = abs(hist.history_mu - base.implied["base"]) > 0.05
    return {"actions": actions, "beta_lo": min(bracket), "beta_hi": max(bracket),
            "contradiction_detected": contradiction, "history_run": hist}
