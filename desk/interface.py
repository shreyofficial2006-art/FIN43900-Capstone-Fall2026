"""
interface.py - the contract between the corporate and the investment component.

The corporate component (Costco valuation) hands the investment component
(Maple allocator) one object, ValuationHandoff. Before the allocator may use it,
validate_handoff() checks the interface the way Week 15's interface audit asks:
entity, currency, as-of date, price basis, units, scale, ordering and corporate
events. Any failure raises HandoffError and the allocator refuses the handoff
(the system then reports EVIDENCE INSUFFICIENT for the sleeve instead of using a
number it cannot trust).

What crosses the interface (all decimals per year, USD):
  expected_return   implied cost of equity at the market price (base case)
  expected_low/high the same in the low and high operating cases
  required_return   CAPM cost of equity (rf + beta x ERP), same date
  admit             True only if expected_return >= required_return: the price
                    must at least pay for the stock's market risk before a
                    single-name sleeve is allowed (cap = policy cap), else cap = 0.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from datetime import date


class HandoffError(ValueError):
    """The corporate output breaks the interface contract."""


@dataclass(frozen=True)
class ValuationHandoff:
    ticker: str
    entity: str
    currency: str
    as_of: date                    # valuation date = price date
    price: float                   # USD per share
    price_basis: str               # "close, ex-dividend" etc.
    dcf_value_low: float           # USD per share
    dcf_value_base: float
    dcf_value_high: float
    expected_return: float         # decimal per year (implied cost of equity, base)
    expected_low: float
    expected_high: float
    required_return: float         # decimal per year (CAPM)
    beta: float
    rf: float
    erp: float
    special_dividend_ps: float     # USD per share declared and unpaid on as_of
    special_dividend_deducted: bool
    events: tuple = field(default_factory=tuple)   # (date, description) pairs
    source: str = ""

    @property
    def alpha(self) -> float:
        return self.expected_return - self.required_return

    @property
    def admit(self) -> bool:
        return self.expected_return >= self.required_return

    def as_dict(self) -> dict:
        d = asdict(self)
        d["as_of"] = self.as_of.isoformat()
        d["alpha"] = self.alpha
        d["admit"] = self.admit
        return d


RANGE = (-0.10, 0.30)          # plausible expected returns, decimal per year


def evaluate_handoff(h: ValuationHandoff, review_date: date, allocator_price: float,
                     expected_ticker: str = "COST") -> list[dict]:
    """Every interface rule with its measured value and pass/FAIL (never raises)."""
    rows = []

    def rule(name, value, ok, why):
        rows.append({"rule": name, "value": value, "pass": bool(ok), "why": why})

    rule("Entity and ticker", f"{h.ticker} / {h.entity}",
         h.ticker == expected_ticker and "Costco" in h.entity,
         "the valuation must be of the security the allocator holds")
    rule("Currency", h.currency, h.currency == "USD", "fund and valuation both in USD")
    rule("As-of date equals the allocator's review date", f"{h.as_of} vs {review_date}",
         h.as_of == review_date, "no mixing of a stale valuation with today's portfolio")
    gap = abs(h.price / allocator_price - 1) if allocator_price else float("inf")
    rule("Price matches the allocator's close on the review date (within 0.5%)",
         f"{h.price:,.2f} vs {allocator_price:,.2f} ({gap:.2%})", gap <= 0.005,
         "catches a stale or mistyped price, e.g. Project 1's $989.11 of 16 Oct")
    vals = [h.expected_low, h.expected_return, h.expected_high, h.required_return]
    rule("Expected returns are decimals per year within -10% to 30%",
         ", ".join(f"{v:.4f}" for v in vals),
         all(math.isfinite(v) and RANGE[0] <= v <= RANGE[1] for v in vals),
         "catches a percent-vs-decimal slip (4.2 instead of 0.042)")
    rule("Case ordering low <= base <= high (value and expected return)",
         f"{h.dcf_value_low:,.0f} <= {h.dcf_value_base:,.0f} <= {h.dcf_value_high:,.0f}",
         h.dcf_value_low <= h.dcf_value_base <= h.dcf_value_high
         and h.expected_low <= h.expected_return <= h.expected_high,
         "a scenario mix-up shows up as broken ordering")
    rule("Declared, unpaid special dividend deducted when the price is ex-dividend",
         f"${h.special_dividend_ps:.2f}/share, deducted={h.special_dividend_deducted}",
         h.special_dividend_ps == 0 or h.special_dividend_deducted,
         "the 30 Nov price excludes the $30; the bridge must too")
    rule("Required return is rf + beta x ERP", f"{h.required_return:.4f}",
         abs(h.required_return - (h.rf + h.beta * h.erp)) < 1e-9, "one definition everywhere")
    return rows


def validate_handoff(h: ValuationHandoff, review_date: date, allocator_price: float,
                     expected_ticker: str = "COST") -> list[dict]:
    """The allocator's gate: returns the rows, or raises HandoffError naming every failed rule."""
    rows = evaluate_handoff(h, review_date, allocator_price, expected_ticker)
    failed = [r["rule"] for r in rows if not r["pass"]]
    if failed:
        raise HandoffError("handoff refused: " + "; ".join(failed))
    return rows
