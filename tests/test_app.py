"""The app starts, shows the two-part recommendation and reacts to a control."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_runs_and_reacts():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    heads = [s.value for s in at.subheader]
    assert heads[0].startswith("1. Action: DO NOT ADD") and heads[1].startswith("2. System: APPROVE")
    at.number_input(key="price").set_value(250.0).run()
    assert not at.exception
    assert at.subheader[0].value.startswith("1. Action: ADD a Costco sleeve")
    at.sidebar.button[0].click().run()                       # Reset restores the inputs AND the result
    assert at.number_input(key="price").value == 1079.73
    assert at.subheader[0].value.startswith("1. Action: DO NOT ADD")
