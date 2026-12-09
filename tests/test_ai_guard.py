"""AI component guard. The dictionaries below are SYNTHETIC test fixtures written by hand
to exercise each guard rule; they are not model outputs. Real model outputs are the
recorded calls in data/ai/, tested at the end of this file."""
import copy
import json

import pytest

from desk import ai_reader as A

OCT = A.read_release(A.DECISION_RELEASE)
NOV = A.read_release(A.LIVE_CHECK_RELEASE)
GOOD = {"release_period": "October; four weeks ended November 1, 2026", "ytd_weeks": 9,
        "total_company_comp_reported_ytd_pct": 11.3, "total_company_comp_ex_gas_fx_ytd_pct": 7.5,
        "total_company_comp_ex_gas_fx_month_pct": 7.3, "us_comp_ex_gas_fx_ytd_pct": 8.1,
        "evidence": {"total_company_comp_ex_gas_fx_ytd_pct": "Total Company 7.3% 7.5%",
                     "ytd_weeks": "Net sales for the first nine weeks were $54.52 billion"}, "caveats": ""}


def bad(**kw):
    x = copy.deepcopy(GOOD)
    x.update(kw)
    return x


def test_correct_reading_accepted_and_blended():
    rep = A.guard(GOOD, OCT)
    assert rep.accepted, rep.failed()
    drv, _ = A.apply_to_driver(rep)
    assert drv == pytest.approx((9 * 0.075 + 43 * 0.05) / 52)


@pytest.mark.parametrize("fixture,rule", [
    (bad(total_company_comp_ex_gas_fx_ytd_pct=8.1), "G5"),     # U.S. row instead of Total Company
    (bad(total_company_comp_ex_gas_fx_ytd_pct=11.3), "G5"),    # reported table instead of ex-gas/FX
    (bad(total_company_comp_ex_gas_fx_ytd_pct=0.075), "G3"),   # decimal instead of percent
    (bad(total_company_comp_ex_gas_fx_ytd_pct=7.9), "G3"),     # a number that is not in the release
    (bad(evidence={"total_company_comp_ex_gas_fx_ytd_pct": "Total Company comps were 7.5%"}), "G4"),
    (bad(ytd_weeks=13), "G8"),                                 # weeks not in this release
    ({"text": "no json"}, "G1"),
])
def test_each_planted_error_is_rejected(fixture, rule):
    rep = A.guard(fixture, OCT)
    assert not rep.accepted
    assert any(f.startswith(rule) for f in rep.failed()), rep.failed()


def test_quarter_end_layout_needs_the_ytd_column():
    nov = {"release_period": "November", "ytd_weeks": 13, "total_company_comp_reported_ytd_pct": 10.8,
           "total_company_comp_ex_gas_fx_ytd_pct": 7.6, "total_company_comp_ex_gas_fx_month_pct": 8.0,
           "us_comp_ex_gas_fx_ytd_pct": 8.3,
           "evidence": {"total_company_comp_ex_gas_fx_ytd_pct": "Total Company 8.0% 7.7% 7.6%",
                        "ytd_weeks": "Net sales for the first thirteen weeks were $80.98 billion"}}
    assert A.guard(nov, NOV).accepted
    assert not A.guard({**nov, "total_company_comp_ex_gas_fx_ytd_pct": 7.7}, NOV).accepted   # Q1 column


def test_rejected_or_missing_reading_falls_back_to_project1():
    assert A.apply_to_driver(None)[0] is None
    assert A.apply_to_driver(A.guard(bad(total_company_comp_ex_gas_fx_ytd_pct=8.1), OCT))[0] is None


def test_parse_tolerates_fences():
    assert A.parse_content("```json\n" + json.dumps(GOOD) + "\n```")["ytd_weeks"] == 9
    assert A.parse_content(None) is None


def test_recorded_calls_are_real_and_replay_deterministically():
    recs = sorted(A.RECORDS.glob("*.json"))
    if not recs:
        pytest.skip("no recorded GenAI Studio call yet (run python run_ai.py --live)")
    for p in recs:
        rec = json.loads(p.read_text(encoding="utf-8"))
        assert rec["endpoint"].startswith("https://genai.rcac.purdue.edu/")
        text = A.read_release(rec["release_file"].split("/")[-1])
        assert A.sha256_text(text) == rec["release_sha256"]          # same release the model saw
        r1 = A.guard(A.parse_content(rec["content"]), text)
        r2 = A.guard(A.parse_content(rec["content"]), text)
        assert r1.accepted == r2.accepted and r1.failed() == r2.failed()
