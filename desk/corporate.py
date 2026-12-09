"""
corporate.py - the CORPORATE component: Costco (COST) FCFF valuation.

Reused from Project 1 (repo FIN439-Project1-Costtco, engine.cjs, JavaScript) and
ported line by line to Python for the capstone. The port is tested against the
Project 1 engine's own outputs (tests/test_corporate.py: $344.196 base, $210.560
low, $489.722 high, reverse-DCF growth 7.0735%), so the reuse is exact before any
capstone change is made.

Capstone repairs and extensions (each one is a named, switchable parameter so the
Project 1 result can always be reproduced):
  * valuation date and price moved to the integrated as-of date (30 Nov 2026);
  * the $30 special dividend (record 24 Nov, paid 4 Dec 2026) is deducted in the
    equity bridge, because the 30 Nov price is already ex-dividend;
  * beta is estimated from monthly returns instead of assumed (Project 1 feedback);
  * FY2027 comparable-sales growth can come from the AI release reader (guarded);
  * implied_cost_of_equity(): the expected return that the market price implies
    for these cash flows - the number handed to the investment component.

Units: USD millions, except per-share dollars and decimal rates.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
P1_INPUTS = ROOT / "data" / "p1_costco_inputs.json"
FISCAL_YEAR_END = date(2026, 8, 30)       # FY2026 balance-sheet date (52 weeks)


class ValuationError(ValueError):
    """A broken statement, an out-of-bounds driver or an impossible valuation."""


def _assert(cond: bool, msg: str) -> None:
    if not cond:
        raise ValuationError(msg)


def _near(a: float, b: float, msg: str, tol: float = 1e-6) -> None:
    _assert(abs(a - b) < tol, f"{msg}: {a} vs {b}")


def load_p1_inputs(path: Path | str = P1_INPUTS) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Drivers and checks (Project 1, unchanged)
# ---------------------------------------------------------------------------
CAPSTONE_BOUNDS = {"compGrowthFY2027": [-0.02, 0.12], "beta": [0.3, 1.5],
                   "erp": [0.03, 0.07], "rf": [0.0, 0.08]}


def drivers(d: dict, change: dict | None = None) -> dict:
    p = {**d["defaults"], **(change or {})}
    bounds = {**d["bounds"], **CAPSTONE_BOUNDS}
    for k, (lo, hi) in bounds.items():
        if p.get(k) is not None:
            v = p[k]
            _assert(isinstance(v, (int, float)) and math.isfinite(v) and lo <= v <= hi,
                    f"{k} outside defended bounds {lo} to {hi}")
    return p


def historical_checks(d: dict) -> bool:
    h = d["historical"]
    _near(h["sales"] + h["fees"], h["revenue"], "base revenue")
    _near(h["revenue"] - h["merchCost"] - h["sga"], h["ebit"], "base EBIT")
    _near(h["ebit"] - h["interestExpense"] + h["interestOther"], h["pretax"], "base PBT")
    _near(h["pretax"] - h["tax"], h["netIncome"], "base NI")
    _near(h["cash"] + h["shortInvestments"] + h["ar"] + h["inventory"] + h["oca"] + h["ppe"]
          + h["opROU"] + h["ola"], h["assets"], "base asset sum")
    _near(h["ap"] + h["payroll"] + h["rewards"] + h["deferredFees"] + h["debtCurrent"] + h["ocl"]
          + h["debtLong"] + h["opLeaseLong"] + h["oll"], h["liabilities"], "base liability sum")
    _near(h["assets"] - h["liabilities"], h["equity"], "base balance sheet")
    _near(h["cashBegin"] + h["cfo"] + h["cfi"] + h["cff"] + h["fx"], h["cash"], "base cash tie")
    return True


def forecast(d: dict, change: dict | None = None) -> dict:
    """Five-year statements FY2027-FY2031. Identical to Project 1's forecast(),
    except that FY2027 sales growth can use compGrowthFY2027 (capstone)."""
    historical_checks(d)
    p = drivers(d, change)
    h = d["historical"]
    prev = dict(h)
    prev["nwc"] = (h["ar"] + h["inventory"] + h["oca"] - h["ap"] - h["payroll"] - h["rewards"]
                   - h["deferredFees"] - (h["ocl"] - h["financeLeaseCurrent"] - h["opLeaseCurrent"]))
    prev["avgStores"] = (h["priorWarehouses"] + h["warehouses"]) / 2
    prev["avgMembers"] = (h["priorMembers"] + h["members"]) / 2
    rows = []
    for i in range(5):
        y = {"year": 2027 + i, "warehouses": prev["warehouses"] + p["newWarehouses"],
             "members": prev["members"] * (1 + p["memberGrowth"])}
        y["avgStores"] = (prev["warehouses"] + y["warehouses"]) / 2
        y["avgMembers"] = (prev["members"] + y["members"]) / 2
        comp = p["compGrowth"]
        if i == 0 and p.get("compGrowthFY2027") is not None:
            comp = p["compGrowthFY2027"]
        y["compGrowth"] = comp
        y["sales"] = prev["sales"] * (y["avgStores"] / prev["avgStores"]) * (1 + comp)
        yield_growth = max(0.0, p["feeYield"] - i * 0.005)
        y["fees"] = prev["fees"] * (y["avgMembers"] / prev["avgMembers"]) * (1 + yield_growth)
        y["revenue"] = y["sales"] + y["fees"]
        y["merchCost"] = y["sales"] * (1 - p["merchMargin"])
        y["sga"] = y["sales"] * p["sgaRate"]
        y["ebit"] = y["revenue"] - y["merchCost"] - y["sga"]
        y["daNonFinance"] = y["sales"] * p["nonFinanceDaRate"]
        y["financeAmort"] = h["financeAmort"] * (y["sales"] / h["sales"])
        y["da"] = y["daNonFinance"] + y["financeAmort"]
        y["sbc"] = y["sales"] * p["sbcRate"]
        y["interestExpense"] = h["interestExpense"]
        y["interestIncome"] = max(0.0, prev["cash"] + h["shortInvestments"]) * 0.0282
        y["pretax"] = y["ebit"] - y["interestExpense"] + y["interestIncome"]
        y["tax"] = y["pretax"] * p["taxRate"]
        y["netIncome"] = y["pretax"] - y["tax"]
        y["ar"] = y["sales"] * (h["ar"] / h["sales"])
        y["inventory"] = y["merchCost"] / 365 * p["inventoryDays"]
        y["oca"] = y["sales"] * (h["oca"] / h["sales"])
        y["ap"] = y["merchCost"] * (h["ap"] / h["merchCost"])
        y["payroll"] = y["sales"] * (h["payroll"] / h["sales"])
        y["rewards"] = y["sales"] * (h["rewards"] / h["sales"])
        y["deferredFees"] = y["fees"] * (h["deferredFees"] / h["fees"])
        y["oclOperating"] = y["sales"] * ((h["ocl"] - h["financeLeaseCurrent"] - h["opLeaseCurrent"]) / h["sales"])
        y["ocl"] = y["oclOperating"] + h["financeLeaseCurrent"] + h["opLeaseCurrent"]
        y["nwc"] = (y["ar"] + y["inventory"] + y["oca"] - y["ap"] - y["payroll"] - y["rewards"]
                    - y["deferredFees"] - y["oclOperating"])
        y["deltaNwc"] = y["nwc"] - prev["nwc"]
        y["capex"] = y["sales"] * p["capexRate"]
        y["financeAdditions"] = y["financeAmort"]
        y["financePrincipal"] = y["financeAmort"]
        y["cfo"] = y["netIncome"] + y["da"] + y["sbc"] - y["deltaNwc"]
        y["cfi"] = -y["capex"]
        y["dividends"] = y["netIncome"] * p["dividendPayout"]
        y["cff"] = -y["dividends"] - y["financePrincipal"]
        y["fx"] = 0.0
        y["cash"] = prev["cash"] + y["cfo"] + y["cfi"] + y["cff"]
        y["shortInvestments"] = h["shortInvestments"]
        y["ppe"] = prev["ppe"] + y["capex"] - y["daNonFinance"]
        y["opROU"] = h["opROU"]
        y["ola"] = h["ola"]
        y["assets"] = (y["cash"] + y["shortInvestments"] + y["ar"] + y["inventory"] + y["oca"]
                       + y["ppe"] + y["opROU"] + y["ola"])
        y["debtCurrent"] = h["debtCurrent"]
        y["debtLong"] = h["debtLong"]
        y["opLeaseLong"] = h["opLeaseLong"]
        y["oll"] = h["oll"]
        y["liabilities"] = (y["ap"] + y["payroll"] + y["rewards"] + y["deferredFees"] + y["debtCurrent"]
                            + y["ocl"] + y["debtLong"] + y["opLeaseLong"] + y["oll"])
        y["equity"] = prev["equity"] + y["netIncome"] - y["dividends"] + y["sbc"]
        y["bsResidual"] = y["assets"] - y["liabilities"] - y["equity"]
        y["cashResidual"] = y["cash"] - prev["cash"] - y["cfo"] - y["cfi"] - y["cff"]
        y["fcff"] = y["ebit"] * (1 - p["taxRate"]) + y["da"] - y["capex"] - y["financeAdditions"] - y["deltaNwc"]
        y["fcffFromCfo"] = (y["cfo"] + (y["interestExpense"] - y["interestIncome"]) * (1 - p["taxRate"])
                            - y["capex"] - y["financeAdditions"] - y["sbc"])
        _near(y["bsResidual"], 0, f"forecast balance sheet FY{y['year']}", 1e-5)
        _near(y["cashResidual"], 0, f"cash tie FY{y['year']}", 1e-5)
        _near(y["fcff"], y["fcffFromCfo"], f"FCFF independent CFO bridge FY{y['year']}", 1e-5)
        _assert(y["cash"] >= 0, "Cash deficit: financing plan required")
        _assert(y["ppe"] > 0, "PPE negative")
        rows.append(y)
        prev = y
    return {"parameters": p, "years": rows}


# ---------------------------------------------------------------------------
# Market context: what changes between Project 1 (16 Oct) and the capstone
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Market:
    valuation_date: date            # discounting and the equity bridge start here
    price: float                    # USD per share, the close on valuation_date
    price_basis: str                # e.g. "close, ex-dividend"
    current_shares: float           # millions, for market-value weights (cover page)
    special_dividend_total: float = 0.0   # USD millions declared, unpaid, stock ex-dividend
    special_dividend_ps: float = 0.0      # USD per share (for reporting)

    @staticmethod
    def project1(d: dict) -> "Market":
        c = d["contract"]
        return Market(date.fromisoformat(c["valuationDate"]), float(c["price"]),
                      "unadjusted close (Project 1)", float(c["currentShares"]))


def _stub_years(valuation_date: date) -> float:
    return (valuation_date - FISCAL_YEAR_END).days / 365.25


@dataclass
class Valuation:
    price: float                  # intrinsic value per diluted share (USD)
    ev: float
    equity: float
    wacc: float
    ke: float
    we: float
    wd: float
    after_tax_kd: float
    pv_flows: list
    pv_terminal: float
    terminal_share: float
    excess_cash: float
    special_dividend_deducted: float
    stub_years: float
    years: list
    parameters: dict
    market_price: float
    action: str

    @property
    def upside(self) -> float:
        return self.price / self.market_price - 1.0


def _value_at_rate(d: dict, f: dict, market: Market, rate: float, g: float) -> tuple:
    """EV and equity per share when the FCFF are discounted at `rate`."""
    p, h = f["parameters"], d["historical"]
    stub = _stub_years(market.valuation_date)
    years = f["years"]
    pv_flows = [y["fcff"] * ((1 - stub) if i == 0 else 1.0) / (1 + rate) ** (i + 1 - stub)
                for i, y in enumerate(years)]
    last = years[4]
    terminal_nopat = last["ebit"] * (1 - p["taxRate"]) * (1 + g)
    terminal_reinvestment = terminal_nopat * g / p["terminalROIC"]
    terminal_fcff = terminal_nopat - terminal_reinvestment
    terminal_ev = terminal_fcff / (rate - g)
    pv_terminal = terminal_ev / (1 + rate) ** (5 - stub)
    ev = sum(pv_flows) + pv_terminal
    debt = h["debtCurrent"] + h["debtLong"] + h["financeLease"]
    y0 = years[0]
    stub_cash_change = stub * (y0["cfo"] + y0["cfi"] + y0["cff"])
    valuation_cash = h["cash"] + stub_cash_change - market.special_dividend_total
    valuation_revenue = h["revenue"] + stub * (y0["revenue"] - h["revenue"])
    operating_cash = valuation_revenue * p["operatingCashPct"]
    excess_cash = max(0.0, valuation_cash - operating_cash)
    # A declared, unpaid dividend that pushes cash below the operating reserve is
    # a claim on the company: it is deducted, never silently absorbed by the reserve.
    shortfall = min(0.0, valuation_cash - operating_cash) if market.special_dividend_total else 0.0
    equity = ev + excess_cash + shortfall + h["shortInvestments"] - debt
    per_share = equity / h["dilutedShares"]
    return ev, equity, per_share, pv_flows, pv_terminal, excess_cash + shortfall, debt


def value(d: dict, change: dict | None = None, market: Market | None = None) -> Valuation:
    """Project 1's value(), with the market context made explicit."""
    market = market or Market.project1(d)
    f = forecast(d, change)
    p, h = f["parameters"], d["historical"]
    debt = h["debtCurrent"] + h["debtLong"] + h["financeLease"]
    e = market.price * market.current_shares
    ke = p["rf"] + p["beta"] * p["erp"]
    we, wd = e / (e + debt), debt / (e + debt)
    akd = p["costDebt"] * (1 - p["taxRate"])
    wacc = p["waccOverride"] if p.get("waccOverride") is not None else we * ke + wd * akd
    g = p["terminalGrowth"]
    _assert(wacc > g, "WACC must exceed terminal growth")
    _assert(p["terminalROIC"] > g, "Terminal ROIC must exceed growth")
    ev, equity, per_share, pv_flows, pv_terminal, excess, _ = _value_at_rate(d, f, market, wacc, g)
    if per_share >= market.price * 1.2:
        action = "INITIATE (conditional)"
    elif per_share >= market.price * 0.8:
        action = "WATCH / DEFER"
    else:
        action = "DO NOT INITIATE"
    return Valuation(per_share, ev, equity, wacc, ke, we, wd, akd, pv_flows, pv_terminal,
                     pv_terminal / ev, excess, market.special_dividend_total,
                     _stub_years(market.valuation_date), f["years"], p, market.price, action)


def implied_wacc(d: dict, change: dict | None = None, market: Market | None = None,
                 target_price: float | None = None) -> float:
    """The single discount rate at which these FCFF are worth the market price
    (an internal rate of return on the whole firm). Bisection, 200 steps."""
    market = market or Market.project1(d)
    target = market.price if target_price is None else target_price
    f = forecast(d, change)
    g = f["parameters"]["terminalGrowth"]
    lo, hi = g + 1e-6, 0.60
    for _ in range(200):
        mid = (lo + hi) / 2
        per_share = _value_at_rate(d, f, market, mid, g)[2]
        if per_share > target:
            lo = mid           # value too high -> rate too low
        else:
            hi = mid
    return (lo + hi) / 2


def implied_cost_of_equity(d: dict, change: dict | None = None,
                           market: Market | None = None,
                           target_price: float | None = None) -> float:
    """Expected annual return on the SHARES implied by the price and these cash flows.
    The firm-level IRR r* blends equity and debt: r* = we*ke + wd*kd(1-t), so
    ke* = (r* - wd*kd(1-t)) / we, with the same market weights as the WACC."""
    market = market or Market.project1(d)
    r = implied_wacc(d, change, market, target_price)
    p = drivers(d, change)
    h = d["historical"]
    debt = h["debtCurrent"] + h["debtLong"] + h["financeLease"]
    e = market.price * market.current_shares
    we, wd = e / (e + debt), debt / (e + debt)
    return (r - wd * p["costDebt"] * (1 - p["taxRate"])) / we


def reverse_growth(d: dict, market: Market | None = None, change: dict | None = None) -> float:
    """Project 1's reverse DCF: perpetual growth that justifies the price with the
    base operating forecast, WACC and terminal ROIC held fixed."""
    market = market or Market.project1(d)
    lo, hi = 0.0, 0.09
    for _ in range(70):
        mid = (lo + hi) / 2
        try:
            clone = {**d, "bounds": {**d["bounds"], "terminalGrowth": [0, 0.09]}}
            v = value(clone, {**(change or {}), "terminalGrowth": mid}, market).price
        except ValuationError:
            hi = mid
            continue
        if v < market.price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def sensitivity(d: dict, market: Market | None = None, change: dict | None = None,
                waccs=(0.065, 0.075, 0.085, 0.095, 0.105),
                growths=(0.015, 0.02, 0.025, 0.03, 0.035)) -> list[dict]:
    return [{"wacc": w, "values": [value(d, {**(change or {}), "waccOverride": w, "terminalGrowth": g},
                                         market).price for g in growths]} for w in waccs]
