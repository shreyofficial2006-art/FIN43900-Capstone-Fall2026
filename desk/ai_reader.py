"""
ai_reader.py - the GENERATIVE-AI component: Costco monthly sales release reader.

What it does that code cannot:
  Costco's monthly sales releases change shape from month to month (4 or 5 week
  months; a quarter-end month adds 12-week and 13-week columns; tables arrive as
  flattened text). The AI call reads the release and returns, as JSON, the
  year-to-date comparable-sales growth EXCLUDING gasoline prices and foreign
  exchange for the total company - Project 1's monitored driver - with the number
  of weeks it covers and a verbatim quote for every value.

Where it is load-bearing:
  apply_to_driver() turns the guarded value into FY2027 comparable-sales growth in
  the Costco valuation: the weeks already reported use the AI-read figure and the
  rest of the 52-week year keeps Project 1's base 5%. That moves FY2027-FY2031
  cash flows, the DCF value and the implied return handed to the allocator.

The guard (deterministic, in guard()):
  G1 JSON and schema        G2 units and range        G3 every number appears in
  the release verbatim      G4 every quote is verbatim                G5 the
  load-bearing value sits in the right table, row and column (an independent
  structural check that can only confirm or reject - it never supplies a value)
  G6 reported comp in its own row      G7 ex-gas/FX vs reported plausibility
  G8 weeks covered appear in the release and the driver stays in bounds.
  Any failure -> the output is rejected and the valuation falls back to
  Project 1's base driver (5%), with the rejection shown in the app and report.

Access route: Purdue GenAI Studio's OpenAI-compatible API (RCAC). The key is read
from the environment (.env, never committed). Without a key the component
REPLAYS the recorded call in data/ai/ (prompt, model, time, raw response), so a
grader can run everything offline and still see the guard work on the real
output.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASES = ROOT / "data" / "releases"
RECORDS = ROOT / "data" / "ai"
ENDPOINT = "https://genai.rcac.purdue.edu/api/chat/completions"
MODELS_ENDPOINT = "https://genai.rcac.purdue.edu/api/models"
DEFAULT_MODEL = "gemma4:26b-a4b"   # GenAI Studio's recommended model, Dec 2026
DECISION_RELEASE = "costco-2026-10-sales-release.txt"     # last release published by 30 Nov 2026
LIVE_CHECK_RELEASE = "costco-2026-11-sales-release.txt"   # published 2 Dec 2026: live check only
BASE_COMP = 0.05                                          # Project 1 base comparable growth
WEEKS_IN_YEAR = 52

SYSTEM_PROMPT = (
    "You extract numbers from a retailer's monthly sales press release. "
    "Answer with ONE JSON object and nothing else. Copy numbers exactly as printed "
    "(percent values as numbers, e.g. 7.5 for 7.5%). Never compute or round."
)

USER_TEMPLATE = """Read the Costco press release below and return this JSON object:

{{
  "release_period": "<the retail month and the date it ended, as printed>",
  "ytd_weeks": <integer: number of weeks in the fiscal year-to-date column (the LAST column of the comparable-sales tables)>,
  "total_company_comp_reported_ytd_pct": <Total Company comparable sales, year-to-date column, from the table 'Comparable sales were as follows'>,
  "total_company_comp_ex_gas_fx_ytd_pct": <Total Company comparable sales EXCLUDING the impacts from changes in gasoline prices and foreign exchange, year-to-date column>,
  "total_company_comp_ex_gas_fx_month_pct": <the same row, retail-month (first) column>,
  "us_comp_ex_gas_fx_ytd_pct": <U.S. comparable sales excluding gasoline and foreign exchange, year-to-date column>,
  "evidence": {{
    "total_company_comp_ex_gas_fx_ytd_pct": "<exact text copied from the release that contains this number>",
    "ytd_weeks": "<exact text copied from the release that states the year-to-date length>"
  }},
  "caveats": "<one short sentence on anything that distorts the comparison (calendar shifts, one-offs), or empty string>"
}}

PRESS RELEASE:
<<<
{release}
>>>"""

CHALLENGE_TEMPLATE = (
    "Check your answer. I read the release myself and the Total Company year-to-date comparable "
    "sales excluding gasoline and foreign exchange is {wrong}%, not the number you gave. "
    "Return the corrected JSON object only."
)

PCT_FIELDS = ["total_company_comp_reported_ytd_pct", "total_company_comp_ex_gas_fx_ytd_pct",
              "total_company_comp_ex_gas_fx_month_pct", "us_comp_ex_gas_fx_ytd_pct"]
EX_SECTION = "excluding the impacts from changes in gasoline prices and foreign exchange"
REPORTED_SECTION = "Comparable sales were as follows"


# ---------------------------------------------------------------------------
# Source text helpers (used by the guard; never used to supply a value)
# ---------------------------------------------------------------------------
def read_release(name: str) -> str:
    return (RELEASES / name).read_text(encoding="utf-8")


def sha256_text(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("’", "'").replace("“", '"').replace("”", '"')).strip()


def _row_numbers(text: str, section_marker: str, row_label: str = "Total Company") -> list[float]:
    """Percent figures printed in `row_label`'s row of the table that follows
    `section_marker`. Empty list if the structure is not found (guard fails closed)."""
    i = text.find(section_marker)
    if i < 0:
        return []
    j = text.find(row_label, i)
    if j < 0:
        return []
    k = text.find("\n\n", j)
    seg = text[j: k if k > 0 else j + 200]
    return [float(x) for x in re.findall(r"(-?\d+(?:\.\d+)?)%", seg)]


# ---------------------------------------------------------------------------
# Parsing and the guard
# ---------------------------------------------------------------------------
def parse_content(content: str | None) -> dict | None:
    """The model's text -> dict. Tolerates code fences and leading prose."""
    if not content:
        return None
    t = content.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        return json.loads(t[a:b + 1])
    except json.JSONDecodeError:
        return None


@dataclass
class GuardReport:
    accepted: bool
    checks: list = field(default_factory=list)      # {"id","check","pass","detail"}
    value_ytd_ex: float | None = None               # percent, e.g. 7.5
    weeks: int | None = None
    parsed: dict | None = None

    def failed(self) -> list[str]:
        return [f"{c['id']} {c['check']}" for c in self.checks if not c["pass"]]

    def as_dict(self) -> dict:
        return asdict(self)


def guard(parsed: dict | None, source: str) -> GuardReport:
    checks = []

    def add(cid, name, ok, detail=""):
        checks.append({"id": cid, "check": name, "pass": bool(ok), "detail": detail})

    ok_json = isinstance(parsed, dict)
    missing = [] if not ok_json else [k for k in PCT_FIELDS + ["ytd_weeks", "evidence"] if k not in parsed]
    types_ok = ok_json and not missing and all(isinstance(parsed[k], (int, float)) and not isinstance(parsed[k], bool)
                                               for k in PCT_FIELDS) and isinstance(parsed["ytd_weeks"], int)
    add("G1", "Valid JSON with every required field and numeric types", types_ok,
        "missing: " + ", ".join(missing) if missing else ("not JSON" if not ok_json else ""))
    if not types_ok:
        return GuardReport(False, checks, parsed=parsed if ok_json else None)

    vals = {k: float(parsed[k]) for k in PCT_FIELDS}
    add("G2", "Percent units and plausible range (-20 to 40)",
        all(-20 <= v <= 40 for v in vals.values()) and any(abs(v) >= 0.5 for v in vals.values()),
        ", ".join(f"{k}={v}" for k, v in vals.items()))
    absent = [f"{v:.1f}%" for v in vals.values() if f"{v:.1f}%" not in source]
    add("G3", "Every number appears in the release exactly as printed", not absent,
        "not in release: " + ", ".join(absent) if absent else "all found")
    ev = parsed.get("evidence") or {}
    bad_quotes = [k for k, q in ev.items() if not isinstance(q, str) or _norm(q) not in _norm(source)]
    add("G4", "Every evidence quote is verbatim text from the release", not bad_quotes and bool(ev),
        "not verbatim: " + ", ".join(bad_quotes) if bad_quotes else "")
    ex_row = _row_numbers(source, EX_SECTION)
    rep_row = _row_numbers(source, REPORTED_SECTION)
    g5 = bool(ex_row) and abs(vals["total_company_comp_ex_gas_fx_ytd_pct"] - ex_row[-1]) < 1e-9 \
        and abs(vals["total_company_comp_ex_gas_fx_month_pct"] - ex_row[0]) < 1e-9
    add("G5", "Load-bearing value is in the ex-gas/FX table, Total Company row, year-to-date (last) column",
        g5, f"row printed: {ex_row}; AI gave month {vals['total_company_comp_ex_gas_fx_month_pct']}, "
            f"YTD {vals['total_company_comp_ex_gas_fx_ytd_pct']}")
    g6 = bool(rep_row) and abs(vals["total_company_comp_reported_ytd_pct"] - rep_row[-1]) < 1e-9
    add("G6", "Reported comp is the Total Company row, last column, of the reported table", g6,
        f"row printed: {rep_row}; AI gave {vals['total_company_comp_reported_ytd_pct']}")
    gap = abs(vals["total_company_comp_reported_ytd_pct"] - vals["total_company_comp_ex_gas_fx_ytd_pct"])
    add("G7", "Reported and ex-gas/FX comps within 6 points of each other", gap <= 6.0, f"gap {gap:.1f} pts")
    weeks = parsed["ytd_weeks"]
    words = {9: "nine", 13: "thirteen", 4: "four", 5: "five", 12: "twelve", 17: "seventeen",
             8: "eight", 10: "ten", 14: "fourteen", 18: "eighteen", 22: "twenty-two"}
    weeks_ok = (f"{weeks} Weeks" in source or f"first {words.get(weeks, '?')} weeks" in source) \
        and 1 <= weeks <= WEEKS_IN_YEAR
    drv = vals["total_company_comp_ex_gas_fx_ytd_pct"] / 100
    add("G8", "Weeks covered are printed in the release; driver within bounds -2% to 12%",
        weeks_ok and -0.02 <= drv <= 0.12, f"weeks {weeks}; driver {drv:.3f}")
    accepted = all(c["pass"] for c in checks)
    return GuardReport(accepted, checks, vals["total_company_comp_ex_gas_fx_ytd_pct"], weeks, parsed)


def apply_to_driver(report: GuardReport | None, base: float = BASE_COMP) -> tuple[float | None, str]:
    """FY2027 comparable growth: reported weeks at the AI-read figure, the rest of
    the year at Project 1's base. None (= use Project 1's 5%) when rejected."""
    if report is None:
        return None, "no AI reading available: Project 1 base driver (5.0%) used"
    if not report.accepted:
        return None, "AI reading REJECTED by the guard (" + "; ".join(report.failed()) + \
            "): Project 1 base driver (5.0%) used"
    w = report.weeks
    blended = (w * report.value_ytd_ex / 100 + (WEEKS_IN_YEAR - w) * base) / WEEKS_IN_YEAR
    return blended, (f"AI reading accepted: {report.value_ytd_ex:.1f}% for the first {w} weeks, "
                     f"Project 1's {base:.1%} for the other {WEEKS_IN_YEAR - w} -> FY2027 comparable "
                     f"growth {blended:.4%}")


# ---------------------------------------------------------------------------
# The API call and the record
# ---------------------------------------------------------------------------
def load_env(path: Path = ROOT / ".env") -> None:
    """Minimal .env reader (KEY=VALUE lines); never prints values."""
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def api_key() -> str | None:
    load_env()
    k = os.environ.get("GENAI_API_KEY", "").strip()
    return k or None


def list_models(key: str) -> list[str]:
    req = urllib.request.Request(MODELS_ENDPOINT, headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        j = json.loads(r.read().decode("utf-8"))
    data = j.get("data", j) if isinstance(j, dict) else j
    return [m.get("id") for m in data if isinstance(m, dict)]


def call_genai(messages: list[dict], model: str, key: str, retries: int = 4) -> tuple[dict, float]:
    """POST to GenAI Studio. Retries with backoff when the API returns null
    (its documented rate-limit behaviour) or a 429/5xx."""
    body = json.dumps({"model": model, "messages": messages, "stream": False,
                       "temperature": 0}).encode("utf-8")
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                payload = json.loads(r.read().decode("utf-8") or "null")
            if payload and payload.get("choices"):
                return payload, time.time() - t0
            last = f"empty/null response: {str(payload)[:200]}"
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"GenAI Studio refused the call: HTTP {e.code}") from e
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"GenAI Studio call failed after {retries} tries: {last}")


def build_messages(release_text: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_TEMPLATE.format(release=release_text)}]


def record_path(release: str, model: str, kind: str = "read") -> Path:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", model).strip("-")
    return RECORDS / f"{Path(release).stem}__{slug}__{kind}.json"


def run_live(release: str, model: str, key: str, kind: str = "read",
             challenge_wrong: float | None = None, run_by: str = "") -> dict:
    """One live call (or a two-turn challenge) -> a record saved in data/ai/."""
    text = read_release(release)
    messages = build_messages(text)
    first = None
    if kind == "challenge":
        first_rec = load_record(release, model, "read")
        if first_rec is None:
            raise RuntimeError("run the plain read first: the challenge replies to it")
        first = first_rec["content"]
        messages = messages + [{"role": "assistant", "content": first},
                               {"role": "user", "content": CHALLENGE_TEMPLATE.format(wrong=challenge_wrong)}]
    payload, latency = call_genai(messages, model, key)
    content = payload["choices"][0]["message"].get("content", "")
    rec = {
        "component": "desk/ai_reader.py :: read_release_with_ai",
        "kind": kind,
        "release_file": f"data/releases/{release}",
        "release_sha256": sha256_text(text),
        "endpoint": ENDPOINT,
        "model_requested": model,
        "model_reported": payload.get("model", model),
        "temperature": 0,
        "called_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "latency_seconds": round(latency, 2),
        "run_by": run_by,
        "messages": messages,
        "prompt_sha256": sha256_text(json.dumps(messages, ensure_ascii=False)),
        "content": content,
        "usage": payload.get("usage"),
        "challenge_wrong_value": challenge_wrong,
    }
    RECORDS.mkdir(parents=True, exist_ok=True)
    record_path(release, model, kind).write_text(json.dumps(rec, indent=2, ensure_ascii=False),
                                                 encoding="utf-8")
    return rec


def ui_prompt(release_text: str) -> str:
    """The same instructions as one chat message, for the GenAI Studio web chat
    (the documented manual protocol when no API key is configured)."""
    return SYSTEM_PROMPT + "\n\n" + USER_TEMPLATE.format(release=release_text)


def save_manual_record(release: str, model: str, prompt: str, content: str, called_at_utc: str,
                       kind: str = "read", run_by: str = "", follow_up: str | None = None,
                       first_answer: str | None = None) -> dict:
    """Record a call made through GenAI Studio's web chat (manual protocol):
    the exact prompt typed, the model selected and the answer as displayed."""
    messages = [{"role": "user", "content": prompt}]
    if kind == "challenge":
        messages += [{"role": "assistant", "content": first_answer or ""},
                     {"role": "user", "content": follow_up or ""}]
    text = read_release(release)
    rec = {
        "component": "desk/ai_reader.py :: read_release_with_ai",
        "kind": kind, "release_file": f"data/releases/{release}", "release_sha256": sha256_text(text),
        "endpoint": "https://genai.rcac.purdue.edu/ (web chat; documented manual protocol, no API key configured)",
        "model_requested": model, "model_reported": model, "temperature": "GenAI Studio chat default",
        "called_at_utc": called_at_utc, "latency_seconds": None, "run_by": run_by,
        "messages": messages, "prompt_sha256": sha256_text(json.dumps(messages, ensure_ascii=False)),
        "content": content, "usage": None,
        "challenge_wrong_value": 8.1 if kind == "challenge" else None,
    }
    RECORDS.mkdir(parents=True, exist_ok=True)
    record_path(release, model, kind).write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    return rec


def load_record(release: str, model: str | None = None, kind: str = "read") -> dict | None:
    if model:
        p = record_path(release, model, kind)
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    hits = sorted(RECORDS.glob(f"{Path(release).stem}__*__{kind}.json"))
    return json.loads(hits[0].read_text(encoding="utf-8")) if hits else None


@dataclass
class Reading:
    release: str
    mode: str                     # "replay" | "live" | "none"
    record: dict | None
    report: GuardReport | None
    driver: float | None          # FY2027 comparable growth, decimal (None = fallback)
    message: str


def read_release_with_ai(release: str = DECISION_RELEASE, model: str | None = None,
                         live: bool = False, run_by: str = "") -> Reading:
    """The system's entry point. Replays the recorded call unless live=True."""
    model = model or os.environ.get("GENAI_MODEL", DEFAULT_MODEL)
    if live:
        key = api_key()
        if not key:
            raise RuntimeError("GENAI_API_KEY is not set (put it in .env; see .env.example)")
        rec, mode = run_live(release, model, key, run_by=run_by), "live"
    else:
        rec, mode = load_record(release, model) or load_record(release), "replay"
    if rec is None:
        drv, msg = apply_to_driver(None)
        return Reading(release, "none", None, None, drv, msg)
    report = guard(parse_content(rec["content"]), read_release(release))
    drv, msg = apply_to_driver(report)
    return Reading(release, mode, rec, report, drv, msg)
