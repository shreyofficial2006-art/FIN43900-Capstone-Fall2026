# Data card - Maple Integrated Decision Desk

> AI disclosure: the data were retrieved with Anthropic Claude (Opus 5.5) operating a browser on my computer; the checks below are recorded in the code and tests. The analysis and the decision are mine. **Education, not investment advice.**

**Integrated as-of date: {{as_of}} (market close).** Both components use it: prices end on 30 Nov 2026, GS2 is the ALFRED vintage dated 30 Nov 2026, the risk-free rate is the 30 Nov 10-year yield, and the valuation is dated 30 Nov 2026. Company documents published on or before 30 Nov are used; the November sales release (2 Dec) and prices after 30 Nov are live checks only.

## 1. Files

| File | Content | Source | Retrieved | SHA-256 (first 12) |
|---|---|---|---|---|
| `data/prices_monthly.csv` | Month-end Adj Close of BIL, IEF, LQD, VT, COST, 2008-06-30 to 2026-11-30 (222 rows) | Yahoo Finance chart API, daily bars (`interval=1d&events=div,splits`), last trading day of each month | 2026-12-09 | see `output/results.md` header |
| `data/cost_close_vs_adjclose.csv` | COST month-end Adj Close and unadjusted close, 2007-01 to 2026-11 | same request | 2026-12-09 | |
| `data/loss_screen_extension_2007_2010.csv` | Project 2's loss-screen file (BIL, IEF, LQD, VTSMX, VGTSX from May 2007) plus Costco's own Adj Close | Project 2 file (unchanged) + the COST request above | 2026-11-19 / 2026-12-09 | |
| `data/gs2_vintages.csv` | GS2 as published on each decision date, 2009-09-30 to 2026-11-30 | ALFRED `alfredgraph.csv?id=GS2&vintage_date=...` | 2026-11-19 (Project 2); 2026-11-30 row added 2026-12-09 | 30 Nov vintage response `be8e9eea0a55` |
| `data/capstone_inputs.json` | As-of date, price and basis, shares, 10-year yield (DGS10 30 Nov 2026 = 4.93%, ALFRED vintage 2026-12-08, response `92ee82ae68f9`), ERP, special dividend, event calendar | ALFRED; Costco releases; Project 1 | 2026-12-09 | |
| `data/p1_costco_inputs.json` | Costco FY2026 statements, normalizations, drivers, bounds, cases, peers - Project 1's inputs | Extracted unchanged from Project 1's `Workbench.html` (embedded data); FY2026 Form 10-K filed 2026-10-07 | 2026-10-19 (Project 1) | |
| `data/releases/*.txt` | Verbatim text of Costco's October sales release (4 Nov), November sales release (2 Dec) and special-dividend release (10 Nov) | GlobeNewswire pages of the releases (identical text in the SEC 8-K exhibit for the dividend) | 2026-12-09 | hashes in `data/ai/*.json` |
| `data/ai/*.json` | Every recorded GenAI Studio call: exact prompt, model, time, raw answer | `run_ai.py --live` | at the call | |

Yahoo response hashes (daily bars, 2007-01-01 to 2026-12-09): BIL `8432dd95fbc9`, IEF `89c9b0c31545`, LQD `242af2cb47e9`, VT `ef7ee594223d`, COST `f68cdbfa745c`.

## 2. Definitions and transformations

- **Monthly return** = Adj Close_t / Adj Close_t-1 - 1 (total return: distributions reinvested). Annual expected return = monthly mean x 12; covariance x 12 (Project 2 conventions, unchanged).
- **Valuation price** = the unadjusted 30 Nov close, $1,079.73, which is **ex-dividend**: the $30 special dividend (declared 10 Nov, record and ex-date 24 Nov, paid 4 Dec) is therefore deducted from cash in the equity bridge ($13,300m, the company's stated total).
- **Beta** = OLS slope of COST on VT monthly total returns, 60 months to Nov 2026 (bracket 36/120/all months). VT is used as the market because it is the fund's own equity holding; this is a choice, recorded as a limitation.
- **Required return** = 10-year Treasury (DGS10, 30 Nov 2026) + beta x ERP (4.5%, Project 1's assumption, bracketed 4.0-5.5%).
- **Implied return** = the discount rate at which Project 1's FCFF forecast and terminal value equal the market price (a firm-level IRR), converted to equity with the same market weights as the WACC.
- **FY2027 comparable growth** = (weeks reported x AI-read year-to-date comp excluding gas and FX + remaining weeks x the case's own growth) / 52; without an accepted AI reading, the case's own growth (Project 1).
- **Stub**: 30 Aug 2026 (fiscal year end) to 30 Nov 2026 = 92 days; only the unelapsed part of FY2027 FCFF is discounted and the cash retained in the stub is estimated (Project 1 method).

## 3. Checks

| Check | Result |
|---|---|
| Monthly returns vs Project 2's frozen snapshot (BIL, IEF, LQD, VT, 221 months) | largest difference 0.0003 percentage points |
| ALFRED GS2 vintage 2026-10-31 re-downloaded vs Project 2's copy | identical SHA-256 |
| DGS10 for 2026-10-16 vs Project 1's Treasury par-curve 10-year | 5.09% = 5.09% |
| Every month-end date identical across the five tickers | yes (data gate) |
| COST November 2026 return, close vs Adj Close | {{cc5_close}} vs {{cc5_adj}}; gap = {{cc5_cash}} a share = the special dividend (CC5) |
| Release texts | stored verbatim; the AI guard's structural check reads the same file the model was sent (hash recorded per call) |

## 4. Revisions, licences and privacy

Yahoo back-adjusts Adj Close after each distribution, so a later download shows different price levels but the same monthly returns; the file is a snapshot as of retrieval. ALFRED vintages are point-in-time and are not revised. Data are used for coursework under each provider's terms; no personal data are stored. The GenAI Studio key lives only in a local `.env` file (git-ignored).
