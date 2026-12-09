"""Interface contract: the base handoff passes; every planted failure is refused."""
from dataclasses import replace
from datetime import date

import pytest

from desk.interface import HandoffError, validate_handoff
from desk.system import run_system


@pytest.fixture(scope="module")
def base():
    return run_system()


def test_base_handoff_passes(base):
    rows = validate_handoff(base.handoff, date(2026, 11, 30), base.price)
    assert all(r["pass"] for r in rows) and len(rows) == 8


@pytest.mark.parametrize("change", [
    {"as_of": date(2026, 10, 16)},                       # stale date
    {"price": 989.11},                                   # stale price
    {"expected_return": 4.22},                           # percent, not decimal
    {"currency": "CAD"},
    {"ticker": "WMT"},
    {"special_dividend_deducted": False},                # ex-dividend price, dividend not deducted
    {"dcf_value_low": 10_000.0},                         # broken case ordering
    {"required_return": 0.20},                           # not rf + beta x ERP
])
def test_each_planted_failure_is_refused(base, change):
    with pytest.raises(HandoffError):
        validate_handoff(replace(base.handoff, **change), date(2026, 11, 30), base.price)


def test_admission_rule(base):
    h = base.handoff
    assert h.admit == (h.expected_return >= h.required_return)
    assert not h.admit          # at $1,079.73 the price does not pay for the risk
