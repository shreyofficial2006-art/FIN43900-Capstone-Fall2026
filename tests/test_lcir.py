"""The Locked Changed-Input runner refuses to run out of order."""
import pytest

import lcir


def test_template_must_be_filled_in():
    with pytest.raises(SystemExit):
        lcir.parse_prediction(lcir.PRED.read_text(encoding="utf-8").replace("input: cost_price", "input: "))


def test_parse_a_complete_prediction():
    text = """```text
input: cost_price
new_value: 700
expected_cost_value_direction: no change
expected_cost_expected_return_direction: up
expected_cost_weight_direction: no change
expected_action: same
why: test only
predicted_by: test
ai_used_for_this_prediction: no
written_at: 2026-12-09
```"""
    p = lcir.parse_prediction(text)
    assert p["new_value"] == 700.0 and p["input"] == "cost_price"


def test_ai_assisted_prediction_refused():
    text = "```text\ninput: cost_price\nnew_value: 700\nexpected_cost_value_direction: up\n" \
           "expected_cost_expected_return_direction: up\nexpected_cost_weight_direction: up\n" \
           "expected_action: same\nwhy: x\npredicted_by: x\nai_used_for_this_prediction: yes\nwritten_at: x\n```"
    with pytest.raises(SystemExit):
        lcir.parse_prediction(text)


def test_direction():
    assert lcir.direction(1, 2, 0.1) == "up" and lcir.direction(2, 1, 0.1) == "down"
    assert lcir.direction(1, 1.05, 0.1) == "no change"
