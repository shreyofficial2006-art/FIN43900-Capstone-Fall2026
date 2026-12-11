# Maple Integrated Decision Desk - FIN 43900 Capstone (Shrey Goyal)

> **AI disclosure:** I used Anthropic Claude (Opus 5.5, in the Claude app) to write the code, retrieve the data and draft the documents, and Purdue GenAI Studio (gemma4:26b-a4b) inside the app to read Costco's monthly sales releases. The full record is in [`docs/validation-and-ai-use.md`](docs/validation-and-ai-use.md). **The analysis and the decision are mine** (Shrey Goyal).
>
> **Education, not investment advice.** The Maple Education Fund is a fictional course client.

**Committee question (as of 30 November 2026):** a trustee proposes putting up to 10% ($100,000) of the Maple Education Fund's $1,000,000 scholarship reserve into Costco (COST) stock. Should the fund do it, and can the committee rely on this system for decisions like it?

**Recommendation** (memo: [`docs/decision-memo.md`](docs/decision-memo.md) · executed output, readable without running anything: [`output/results.md`](output/results.md))

1. **Action: DO NOT ADD a Costco sleeve.** At $1,079.73 (30 Nov close) Costco's price implies **4.22% a year** on my base-case cash flows (range 3.43% to 4.88%), below the **8.73%** its market risk requires and below the 4.74% T-bill yield. Keep the reserve at **BIL 75% / VT 25%** (Project 2's pilot mix, re-checked on 30 Nov). Re-open the question below about **$287** a share, or when Costco's results lift the cash flows enough.
2. **System: APPROVE** for decision use on single-name sleeve proposals, on three conditions: re-run after every Costco filing (next: Q1 FY2027 results, 10 Dec 2026); the AI reader only feeds the valuation behind its guard; the core four-fund allocation stays a Project 2 pilot until the committee resolves its objective/loss-limit conflict.

| | |
|---|---|
| **Intended user** | The Maple Education Fund investment committee: non-specialist trustees deciding a proposal at a December 2026 meeting |
| **Decision** | Add a Costco sleeve (0, 5 or 10% of the reserve) or not; approve, revise, defer or reject the system for this kind of decision |
| **Horizon and constraints** | Project 2's mandate: 7-year reserve, at least 10% in BIL, worst 12-month loss no worse than -15%, 6.5% modeled objective; plus the proposal's own 10% cap on a single stock |
| **As-of date** | 30 November 2026 for both components (prices, GS2 vintage, Treasury yield, valuation date). Company news published by then is used; later news is a live check only |

**Live app (no install):** https://shreyofficial2006-art-fin43900-capstone-fall2026-app-wnl1lg.streamlit.app/

**Videos (Unlisted):** [1 - How I built it with AI](https://youtu.be/8fSDHLZPIMk) (3:41) · [2 - Technical overview](https://youtu.be/7uAiZzRe6oI) (3:59) · [3 - Committee presentation](https://youtu.be/8zedAHaDNgQ) (3:36) · transcripts in [`docs/`](docs)

![The app on the 30 Nov 2026 base case](output/app_decision.png)

## Run it (about 5 minutes the first time)

You need Python 3.11 or newer ([python.org](https://www.python.org/downloads/)) and this repository on your computer (green **Code** button, **Download ZIP**, unzip; or `git clone`). Open a terminal **in the repository folder**, then:

```bash
python -m venv .venv
# Windows:   .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python run_analysis.py          # rebuilds output/results.md and prints the decision line
python -m pytest -q             # the test suite (known answers, contract, guard, cross-component, app)
python -m streamlit run app.py  # opens the app in your browser
```

On a Mac, type `python3` where it says `python` if `python` is not found. **No internet, API key or account is needed**: everything runs from the files in `data/`, and the AI component replays its recorded GenAI Studio call. To make the AI call live, copy `.env.example` to `.env`, paste a Purdue GenAI Studio API key, and run `python run_ai.py --live`.

**Expected:** `run_analysis.py` prints

`DO NOT ADD a Costco sleeve | APPROVE the system | COST implied 4.22% vs required 8.73% | mix BIL 75% / VT 25% | PILOT (objective not met) | modeled 6.08% | worst 12m -13.2%`

### Using the app

- The headline gives the two-part recommendation; five numbers under it show why (implied vs required return, Costco weight, modeled return, worst 12 months).
- **Sidebar "What if...":** move one input and both components re-run. Try **Costco share price = 250**: the price now pays for the risk, the sleeve is admitted at 5% and the system verdict turns to **DEFER**, because at that price the answer depends on which operating case is right. Try **FY2027 growth = Custom** or **Beta = Custom** to see that neither changes today's action.
- **Costco valuation:** the three operating cases, the implied return at the price, the reverse DCF, beta by window, the five-year forecast.
- **Handoff and cross-checks:** the eight-rule interface contract, the five planted cross-component failures (CC1-CC5) and the ten robustness runs.
- **AI release reader:** the recorded GenAI Studio call, the model's exact answer, the eight guard checks and the effect on the valuation; the live check and the challenge.

## How it works

```mermaid
flowchart LR
    R[Costco monthly sales release<br>data/releases/] --> AI[AI release reader<br>GenAI Studio call<br>desk/ai_reader.py]
    AI --> G{Guard G1-G8<br>schema, units, verbatim,<br>table row and column}
    G -- accepted --> V[Costco valuation<br>Project 1 engine in Python<br>desk/corporate.py]
    G -- rejected --> F[Project 1 driver 5%] --> V
    P[Prices, GS2, 10-yr Treasury<br>special dividend<br>data/] --> V
    V --> H[ValuationHandoff<br>implied return, required return,<br>as-of, price, events]
    H --> C{Interface contract<br>8 rules<br>desk/interface.py}
    C -- refused --> N[No sleeve:<br>evidence insufficient]
    C -- accepted --> A[Maple allocator<br>Project 2 engine<br>desk/investment.py]
    P --> A
    A --> D[Two-part recommendation<br>desk/system.py] --> O[app.py · output/results.md]
```

**The material input that crosses the components:** Costco's expected return, measured as the annual return that the 30 Nov price implies for Project 1's cash flows (the implied cost of equity), together with the return its risk requires (CAPM, same date). The allocator admits a Costco sleeve only when the first is at least the second, and then sizes it with the first as Costco's expected return.

| File | What it does |
|---|---|
| [`desk/corporate.py`](desk/corporate.py) | Costco FCFF valuation: Project 1's engine ported line by line from JavaScript; implied cost of equity; reverse DCF; sensitivity |
| [`desk/investment.py`](desk/investment.py) | The Maple allocator: Project 2's engine with a single-name cap and Costco in the loss screen |
| [`desk/interface.py`](desk/interface.py) | The `ValuationHandoff` and its eight-rule contract |
| [`desk/ai_reader.py`](desk/ai_reader.py) | **The generative-AI component:** `read_release_with_ai()` calls GenAI Studio; `guard()` checks the answer; `apply_to_driver()` turns it into FY2027 growth |
| [`desk/system.py`](desk/system.py) | Runs everything end to end; the two-part recommendation; robustness runs; entry price |
| [`desk/checks.py`](desk/checks.py) | The cross-component tests CC1-CC5 |
| [`app.py`](app.py) | The Streamlit app (no math of its own) |
| [`run_analysis.py`](run_analysis.py) | One command: `output/results.md`, `output/results.json`, charts |
| [`run_ai.py`](run_ai.py) | The live GenAI Studio calls, recorded in `data/ai/` |
| [`lcir.py`](lcir.py) | The Locked Changed-Input Record: refuses to run unless the AI-off prediction is committed first |
| [`build_docs.py`](build_docs.py) | Fills every number in this README and `docs/` from the executed output |
| [`tests/`](tests) | Known answers (Projects 1 and 2, Labs 14-15), contract, AI guard, cross-component, LCIR, app, docs |
| [`docs/`](docs) | [Memo](docs/decision-memo.md) · [Validation and AI use](docs/validation-and-ai-use.md) · [Launch post](docs/launch-post.md) · [Data card](docs/data-card.md) · [Manifest](docs/manifest.md) · [Evidence graph](docs/evidence-graph.csv) · [LCIR](docs/lcir/) |

## What I reused, and what I repaired

| From | Reused | Repaired or changed for the capstone |
|---|---|---|
| **Project 1** - Costco valuation ([repo](https://github.com/shreyofficial2006-art/FIN439-Project1-Costtco), `engine.cjs`, JavaScript) | The FCFF engine, statements, checks, low/base/high cases and every FY2026 input (`data/p1_costco_inputs.json`, extracted unchanged from the Project 1 workbench) | Ported to Python and tested for exact parity ($344.196, $210.560, $489.722, reverse growth 7.0735%). Fixed Project 1 feedback: beta is now **estimated** (COST on VT, 60 months: 0.84, bracket 0.52-0.84) instead of assumed 0.65; all data, tests and outputs are committed. Re-dated to 30 Nov 2026 with the $30 special dividend deducted. New: implied cost of equity, entry price, FY2027 growth from the AI reader |
| **Project 2** - Maple allocator ([repo](https://github.com/shreyofficial2006-art/FIN43900-Project2-Fall2026), `engine.py`) | Data gate, conventions, GS2 point-in-time signal, grid search, extended loss screen, decision ladder, stress tools | Parity test on Project 2's own date (75/25 at 6.04%, worst 12 months -13.2%). New: a per-asset cap for the single-name sleeve; Costco's own 2007-08 months in the loss screen; data extended to 30 Nov 2026 (GS2 4.74%). The walk-forward backtest stays in Project 2 |

## Data sources

| Data | Source | As of |
|---|---|---|
| BIL, IEF, LQD, VT, COST month-end Adj Close; COST close | Yahoo Finance chart API (daily bars, last trading day of each month) | Jun-2008 to 30 Nov 2026, retrieved 9 Dec 2026 |
| GS2 vintages (cash expected return) | ALFRED, St. Louis Fed (H.15) | vintage 30 Nov 2026: 4.74% (October) |
| 10-year Treasury (risk-free rate) | ALFRED DGS10 | 30 Nov 2026: 4.93% |
| Costco FY2026 financial statements | Form 10-K filed 7 Oct 2026 (Project 1 inputs, unchanged) | FY ended 30 Aug 2026 |
| $30 special dividend | Costco press release, 10 Nov 2026 (SEC 8-K exhibit 99.1) | record/ex 24 Nov, paid 4 Dec 2026 |
| October and November sales releases | Costco press releases, 4 Nov and 2 Dec 2026 (GlobeNewswire) | the November release is after the cutoff: live check only |

Sources, hashes, transformations and checks: [`docs/data-card.md`](docs/data-card.md).

## Known limitations

- About 80% of the base-case value is terminal value: the implied return depends on long-run growth and returns. The system answers "does the price pay for the risk on these cash flows", not "is Costco mispriced". Even a bull terminal case (ROIC 18%, growth 3.5%) implies only 5.20%.
- The four funds' expected returns are still Project 2's trailing 60-month averages (VT 10.50%); Costco's is forward-looking. The two are not on the same footing; the memo treats this as an open item.
- Beta is estimated against VT (the fund's own equity holding), not a U.S. index; the 36-month estimate has a large standard error.
- The AI reader is tested on two real releases and planted errors; a new release layout can still defeat it. Then the guard rejects and the valuation falls back to Project 1's driver.
- Company information is as of 30 Nov 2026. Costco reports Q1 FY2027 on 10 Dec 2026: a re-run trigger.

No passwords, keys or personal data are stored. `.env` is git-ignored; `.env.example` names the one variable.
