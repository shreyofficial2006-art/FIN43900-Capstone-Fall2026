"""The written record matches the executed output and opens with the two statements."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = json.loads((ROOT / "output" / "results.json").read_text(encoding="utf-8"))
DOCS = {"README": ROOT / "README.md", "memo": ROOT / "docs" / "decision-memo.md",
        "launch post": ROOT / "docs" / "launch-post.md", "validation": ROOT / "docs" / "validation-and-ai-use.md"}


def pct(x):
    return f"{x * 100:.2f}%"


def test_two_opening_statements_first():
    for name, p in DOCS.items():
        head = p.read_text(encoding="utf-8")[:1200]
        assert "AI disclosure" in head and "Education, not investment advice" in head, name
        assert "analysis and the decision are" in head, name


def test_no_unfilled_numbers_in_the_main_documents():
    for p in [DOCS["README"], DOCS["memo"], DOCS["launch post"], ROOT / "docs" / "data-card.md"]:
        assert not re.findall(r"\{\{\w+\}\}", p.read_text(encoding="utf-8")), p.name
    if (ROOT / "output" / "lcir_result.json").exists():
        assert not re.findall(r"\{\{lcir_\w+\}\}", DOCS["validation"].read_text(encoding="utf-8"))


def test_memo_numbers_match_the_output():
    memo = DOCS["memo"].read_text(encoding="utf-8")
    for x in [pct(RES["implied"]["base"]), pct(RES["implied"]["low"]), pct(RES["implied"]["high"]),
              pct(RES["required_return"]), pct(RES["modeled_return"]), f"{RES['worst_12m'] * 100:.1f}%",
              f"${RES['entry_price']:,.0f}", f"${RES['values']['base']:,.0f}", pct(RES["gs2"])]:
        assert x in memo, x


def test_readme_expected_line_matches_run_output():
    readme = DOCS["README"].read_text(encoding="utf-8")
    assert f"COST implied {pct(RES['implied']['base'])} vs required {pct(RES['required_return'])}" in readme
