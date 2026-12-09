"""Cross-component tests (base requirement 5) and robustness of the action."""
import pytest

from desk import checks
from desk.system import Scenario, part_two, robustness, run_system


@pytest.fixture(scope="module")
def base():
    return run_system()


def test_every_planted_interface_failure_is_detected(base):
    for c in checks.all_checks(base):
        assert c["detected"], c


def test_history_vs_valuation_contradiction_flips_the_sleeve(base):
    c = checks.cc1_contradiction(base)
    assert c["history_weights"]["COST"] > 0 and c["valuation_weights"]["COST"] == 0
    assert c["gap_pts"] > 10


def test_special_dividend_is_worth_about_30_a_share(base):
    assert checks.cc2_special_dividend(base)["diff_ps"] == pytest.approx(29.93, abs=0.05)


def test_action_is_robust_and_system_verdict(base):
    rob = robustness(Scenario())
    assert set(rob["actions"].values()) == {"DO NOT ADD a Costco sleeve"}
    verdict, _ = part_two(base, rob)
    assert verdict == "APPROVE"


def test_a_low_enough_price_admits_the_sleeve():
    r = run_system(Scenario(cost_price=250.0))
    assert r.handoff.admit and r.cost_weight > 0


def test_entry_price_is_where_implied_meets_required(base):
    r = run_system(Scenario(cost_price=base.entry_price))
    assert r.implied["base"] == pytest.approx(r.required_return, abs=1e-6)
