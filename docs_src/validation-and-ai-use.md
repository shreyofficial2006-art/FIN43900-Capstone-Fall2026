# Validation and AI Use - Maple Integrated Decision Desk

> **AI disclosure:** I used Anthropic Claude (Opus 5.5, in the Claude app, agent mode) to write the code, retrieve the data and draft the documents and video scripts, and Purdue GenAI Studio ({{ai_model}}) as the in-app AI component. Every material use, its disposition and the check behind it are below. The analysis and the decision are mine (Shrey Goyal). **Education, not investment advice.**

This is the single AI-use and validation record. Numbers come from `output/results.json` (generated {{generated}}) through `build_docs.py`, so they match the memo and the app.

| Look here first | Section |
|---|---|
| Locked Changed-Input Record (AI-off prediction committed before the run) | [1](#1-locked-changed-input-record) |
| Tests: known answers, contract, AI guard, cross-component, robustness | [2](#2-tests-and-results) |
| The generative-AI component, its guard and the case where it was challenged | [3](#3-the-generative-ai-component) |
| Material AI uses while building, with dispositions | [4](#4-material-ai-uses-while-building) |
| Checks I did myself | [5](#5-checks-i-did-myself) |
| Cold runs | [6](#6-cold-runs) |
| Failure budget and limitations | [7](#7-failure-budget-and-limitations) |

## 1. Locked Changed-Input Record

| Field | Record |
|---|---|
| Prediction (human-authored, AI off) | [`docs/lcir/prediction.md`](lcir/prediction.md), committed `{{lcir_commit}}` at {{lcir_committed_at}}, **before** the run |
| Material input changed | `{{lcir_input}}`: {{lcir_old}} -> {{lcir_new}} ({{lcir_units}}) |
| Run | `python lcir.py` at {{lcir_run_at}} UTC; the AI reader replayed its recorded call (no live AI during the run); the script refuses to run if the prediction has uncommitted edits and refuses to overwrite the first run |
| Result file | [`docs/lcir/result.md`](lcir/result.md) and `output/lcir_result.json` |

| Output | Before | After |
|---|---|---|
| Costco DCF value per share (base) | {{lcir_value_before}} | {{lcir_value_after}} |
| Implied return at the price (base) | {{lcir_ret_before}} | {{lcir_ret_after}} |
| Required return (CAPM) | {{lcir_req_before}} | {{lcir_req_after}} |
| Costco weight | {{lcir_w_before}} | {{lcir_w_after}} |
| Allocation | {{lcir_mix_before}} | {{lcir_mix_after}} |
| Committee action | {{lcir_action_before}} | {{lcir_action_after}} |

**Reconciliation:** {{lcir_matches}} predicted items matched (field by field in [`result.md`](lcir/result.md)).

<!-- LCIR-DIAGNOSIS -->

## 2. Tests and results

`python -m pytest -q` runs every test below. Known answers were fixed before this capstone's code existed (Project 1's JavaScript engine, Project 2's submitted result, the course's Lab 14-15 values).

| Test | Type | Expected | Actual | Result |
|---|---|---|---|---|
| Python port vs Project 1 engine: base, low, high value; EV; reverse-DCF growth; WACC x g grid | known answer | $344.196 / $210.560 / $489.722; $147,784m; 7.0735% | identical to 1e-9 | pass |
| Project 2 allocator on its own date (30 Sep 2026), four funds | known answer | 75/0/0/25, 6.04%, worst 12m -13.2% | 75/0/0/25, 6.04%, -13.2% | pass |
| Lab 14 benchmark volatility; Lab 15 minimum-volatility search | known answer | 10.46% (9.90% = correlation term missing); 0/20/25/55 at 6.51% / 9.44% | same | pass |
| Statements articulate every year; a $1m cash error is refused | accounting check | refused | `ValuationError` | pass |
| Drivers outside defended bounds (terminal growth 5%, FY2027 growth 20%) | edge case | refused | refused | pass |
| Special dividend: value with vs without the $13.3bn deduction | event check | $13,300m / 444.427m = $29.93 | {{div_effect}} | pass |
| Implied return reprices the cash flows to the market price; beta never moves it | invariant | equal / unchanged | equal to 1e-6 / unchanged | pass |
| Interface contract: base handoff | contract | 8 of 8 rules | 8 of 8 | pass |
| Interface contract: stale date, stale price, percent units, wrong currency, wrong ticker, dividend not deducted, broken case order, inconsistent CAPM | planted failure (8) | each refused | each refused | pass |
| AI guard: correct reading; U.S. row; reported table; decimal units; invented number; non-verbatim quote; wrong weeks; not JSON; quarter-end Q1 column | planted error (9, hand-written fixtures, not model output) | first accepted, rest rejected by the named rule | same | pass |
| AI guard on every real recorded call: release hash matches, guard deterministic on replay | replay | same result twice | same | pass |
| CC1-CC5 cross-component tests (section 2a) | cross-component | each detected | each detected | pass |
| Robustness: three cases, beta {{beta_lo}}-{{beta_hi}}, ERP 4.0-5.5%, bull terminal, AI off | stress ({{n_runs}} runs) | same action | DO NOT ADD in all | pass |
| Price low enough ($250) admits a sleeve; entry price reprices to the required return | boundary | admitted; equal | admitted at 5%; equal to 1e-6 | pass |
| Single-name cap is a hard rule (Costco at a 30% expected return still capped) | constraint | <= cap | <= cap | pass |
| Stale GS2 vintage refused; no look-ahead in estimates; a missing month refused | data gate | refused / none | refused / none | pass |
| LCIR runner: empty template refused; AI-assisted prediction refused | process | refused | refused | pass |
| App starts, shows both recommendations, reacts to a price change | usability | no exception; ADD at $250 | same | pass |
| Docs: every number in README, memo, launch post filled from the output; opening statements present | consistency | no gaps | no gaps | pass |

**Data cross-checks.** Monthly returns of BIL, IEF, LQD and VT in the new price file match Project 2's frozen snapshot within 0.0003 percentage points over 221 months. The ALFRED GS2 vintage of 31 Oct 2026 has the same SHA-256 as Project 2's copy. DGS10 for 16 Oct 2026 is 5.09%, the Treasury par-curve value Project 1 used, so the 30 Nov risk-free rate ({{rf}}) comes from the same series.

### 2a. Cross-component tests (planted failures at the interface)

| Test | What was planted | What the system did |
|---|---|---|
| **CC1 Contradiction** | Costco's expected return from its own history ({{history_mu}}) instead of the valuation ({{implied_base}}) | History puts 10% in Costco ({{history_mix}}) and reports the 6.5% objective as met ({{history_return}}, {{history_status}}); the valuation keeps Costco at 0%. The system uses the valuation and flags the gap |
| **CC2 Corporate event between the balance sheet and the price** | Bridge that forgets the $30 special dividend (ex 24 Nov) while using the ex-dividend 30 Nov price | Value overstated by {{div_effect}} a share ({{value_base}} -> {{value_without_div}}); the contract refuses that handoff |
| **CC3 Stale date and price** | Project 1's handoff (16 Oct, $989.11) presented at the 30 Nov review | Refused on two rules: as-of date and price |
| **CC4 Units** | Expected return sent as a percent (4.22) instead of a decimal | Refused on the range rule |
| **CC5 Price basis** | Costco's November return on unadjusted closes vs total-return prices | {{cc5_close}} vs {{cc5_adj}}: the gap is {{cc5_cash}} a share of cash, i.e. the dividend. The allocator uses total returns; the valuation uses the ex-dividend close with the dividend deducted |

## 3. The generative-AI component

| | |
|---|---|
| **File and function** | `desk/ai_reader.py :: read_release_with_ai` (the call: `call_genai`; the guard: `guard`; the effect: `apply_to_driver`); live calls: `run_ai.py` |
| **What it does that code cannot** | Reads Costco's monthly sales press release, whose layout changes (4- or 5-week months; a quarter-end month adds 12- and 13-week columns; tables arrive as flattened text), and returns the year-to-date comparable-sales growth **excluding gasoline prices and FX** for the total company, the weeks covered and verbatim quotes, as JSON |
| **Where it is load-bearing** | Sets FY2027 comparable growth in the Costco valuation: the reported weeks at the AI-read figure, the rest of the year at Project 1's base. That moves the five-year cash flows, the value, the implied return and therefore the handoff to the allocator |
| **Access route** | Purdue GenAI Studio API (`https://genai.rcac.purdue.edu/api/chat/completions`), model {{ai_model}}, temperature 0. Key in `.env` (git-ignored). Each call is recorded in `data/ai/` with the exact prompt, prompt hash, release hash, model, time and raw answer; without a key the app replays the record |
| **Guard on its output** | G1 JSON and schema · G2 percent units and range · G3 every number appears in the release · G4 every quote is verbatim · G5 the load-bearing value sits in the ex-gas/FX table, Total Company row, last (year-to-date) column, checked by an independent parser that can only confirm or reject · G6 reported comp in its own row · G7 reported vs ex-gas/FX within 6 points · G8 weeks printed in the release and driver within -2% to 12%. Any failure: rejected, Project 1's 5.0% used, and the rejection is shown |
| **Decision call** | October 2026 release, model {{ai_model}}, called {{ai_called_at}}: {{ai_value}} over {{ai_weeks}} weeks, {{ai_status}}. Effect: {{comp_source}} |

<!-- AI-CHALLENGE -->

## 4. Material AI uses while building

| Date | Tool and model | Used for | Disposition | Independent check |
|---|---|---|---|---|
| 2026-12-09 | Anthropic Claude Opus 5.5 (Claude app, agent mode) | Port of Project 1's `engine.cjs` to Python | Accepted | Parity with the original engine's own outputs to 1e-9 (section 2) |
| 2026-12-09 | Claude | Integration design: the implied cost of equity as the handoff | Modified | Claude's first version let the allocator admit Costco whenever its expected return beat T-bills by any margin: in the high case 4.88% vs 4.74% bought a 5% single-stock sleeve for 0.01 points of return. Replaced by the admission rule (implied return >= CAPM required return) |
| 2026-12-09 | Claude | Price what-ifs | Modified | The first version wrote a hypothetical price into the last month of the return history, which turned a what-if into a -70% "realised" month and moved beta. Caught because the price-ladder table showed the required return changing with the price. Fixed: a price what-if moves the valuation and the reference price only |
| 2026-12-09 | Claude | Data retrieval (Yahoo chart API, ALFRED, Costco releases) through the browser | Accepted after checks | Return match with Project 2's snapshot; GS2 vintage hash; DGS10 vs Project 1's Treasury value; release texts kept verbatim with hashes |
| 2026-12-09 | Claude | Guard, contract, cross-component tests, test suite | Accepted | Each planted failure must be caught by the named rule; one wrong known-answer test written by Claude (made-up inputs for the Lab 14 volatility) failed and was replaced by the course's real Meridian fixture |
| 2026-12-09 | Claude | Drafts of the memo, README, launch post, data card and video scripts | Accepted after my review | Numbers are filled from the executed output by `build_docs.py`; `tests/test_docs.py` fails on any mismatch |
| {{ai_called_at}} | Purdue GenAI Studio, {{ai_model}} | The in-app release reader (section 3) | Decided by the guard, not by me or by the model | G1-G8 |

## 5. Checks I did myself

| # | Check | How | Result |
|---|---|---|---|
| H1 | My changed-input prediction is my own | Written by me with every AI tool closed (19:42:48 ET, 10 Dec 2026), sent to Claude in chat, committed verbatim before `lcir.py` ran (commit shows me as author, Claude as committer; the file carries a provenance note) | see section 1 |
| H2 | The AI's load-bearing number is in the release | I opened `data/releases/costco-2026-10-sales-release.txt` and found the ex-gas/FX table, Total Company row, 9-week column | {{ai_value}}: matches the AI's answer; accepted (shown on screen in Video 1) |
| H3 | The decision is one I can defend | I reviewed the two-part recommendation, the robustness table and the memo before recording Video 3 | I agree with both parts as written |

## 6. Cold runs

| Machine | Who | Steps | Result |
|---|---|---|---|
| Clean Linux container (Python 3.13), not the development folder | Claude, 9 Dec 2026 | Fresh `git clone`, new virtual environment, only the README commands | Installed, `run_analysis.py` printed the expected line, 48 tests passed, 37 seconds end to end, no manual fix |
| Streamlit Community Cloud (a stranger's machine) | deployed from this repository | Cloud build from `requirements.txt` only | {{cloud_status}} |

## 7. Failure budget and limitations

| Priority | Failure mode | Decision impact | Decisive test | Response |
|---|---|---|---|---|
| 1 | Terminal value ({{tv_share}} of value) understates Costco's long-run economics | Could raise the implied return | Bull terminal case: ROIC 18%, growth 3.5% -> implied {{bull_implied}}, still below the lowest required return ({{required_beta_lo}}) | Monitor results; the entry-price trigger covers it |
| 2 | Required return overstated (beta or ERP) | Could admit a sleeve | Beta {{beta_lo}}-{{beta_hi}} and ERP 4.0-5.5%: required {{required_beta_lo}} or more | None needed today; re-estimate at each run |
| 3 | A wrong number crosses the interface (date, price, units, corporate event) | Could admit or reject on bad data | Eight contract rules and CC1-CC5 | Contract refuses; no sleeve until fixed |

Limitations that remain are listed in the [README](../README.md#known-limitations) and the memo's "What the system cannot establish".
