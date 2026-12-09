# Investment Committee Memo - Maple Education Fund: the Costco sleeve proposal

> **AI disclosure:** I used Anthropic Claude (Opus 5.5, Claude app) to write the code, retrieve the data and draft this memo, and Purdue GenAI Studio ({{ai_model}}) inside the system to read Costco's sales releases. The record of every material AI use and check is [`validation-and-ai-use.md`](validation-and-ai-use.md). The analysis and the decision are mine. **Education, not investment advice.**

**To:** Investment Committee, Maple Education Fund ($1,000,000 scholarship reserve; fictional course client)
**From:** Shrey Goyal, lead analyst · **Meeting:** December 2026 · **As of:** {{as_of}} close for every input (prices, GS2 vintage, Treasury yield, valuation date). Costco news published by that date is used; anything later is a live check only.

## Recommendation

1. **Action: do not add a Costco sleeve now.** Keep the reserve at **{{weights}}** (Project 2's pilot mix, re-checked on 30 Nov: modeled {{modeled_return}} a year, worst 12 months {{worst12}}). Re-open the proposal only if Costco trades below about **{{entry_price}}** a share, or if its results lift the base-case cash flows enough that the implied return reaches the required return.
2. **System: approve it for decision use on single-name sleeve proposals**, on three conditions: (a) re-run it within five business days of every Costco filing or a 10% price move (next: Q1 FY2027 results, 10 Dec 2026); (b) the AI release reader may only feed the valuation behind its guard, with Project 1's driver as the fallback; (c) it does not replace the Project 2 pilot for the core allocation, which stays a pilot until the committee resolves its objective/loss-limit conflict (March 2027).

## Why

A trustee argued that Costco "compounds at 18% a year" and would close the reserve's 0.4-point gap to its 6.5% objective. Our own allocator agrees when it is fed history: with Costco's trailing 60-month average ({{history_mu}}) it puts the full 10% in Costco ({{history_mix}}), reports the objective as **met** ({{history_return}}) and calls it {{history_status}}. The system was built to test exactly that agreement against a valuation.

| Evidence | Number | Where |
|---|---|---|
| Annual return the {{price}} price implies on my Project 1 cash flows | **{{implied_base}}** (low case {{implied_low}}, high {{implied_high}}) | results §3 |
| Return Costco's market risk requires (CAPM: {{rf}} 10-year Treasury + beta {{beta}} x {{erp}} ERP) | **{{required}}**, {{gap_pts}} points above the implied return | results §3 |
| T-bill yield the fund already earns (GS2 as known on 30 Nov) | **{{gs2}}**, above Costco's implied return | results §5 |
| DCF value per share | **{{value_base0}}** (range {{value_low0}} to {{value_high0}}) vs the {{price}} close | results §3 |
| Perpetual growth the price needs with my operating forecast (reverse DCF) | **{{reverse_g}}**, above any defensible long-run nominal growth | results §3 |
| Price at which the implied return reaches the required return (entry price) | about **{{entry_price}}** | results §8 |
| History-based estimate vs valuation-based estimate | {{history_mu}} vs {{implied_base}}: using history flips the sleeve from 0% to 10% | CC1 |

**The result that changed my recommendation** is the source of Costco's expected return: history says add 10% and declare the mandate solved; the valuation says the price already pays for more growth than the business is likely to deliver. History measures what Costco *did* (much of it a rising valuation multiple); the price decides what a buyer *can earn from here*.

**Results that did not change it.** The $30 special dividend moves the value by {{div_effect}} a share (it is deducted because the 30 Nov price is ex-dividend); the AI-read FY2027 growth ({{comp_used}} instead of Project 1's 5.0%) moves it by ${{ai_value_effect}}; the beta dispute (estimate {{beta_60}} vs Project 1's assumed 0.65) moves the DCF value but not the implied return. None closes a {{gap_pts}}-point gap. **One that did not change the action but should change how you read it:** the four funds still use Project 2's trailing averages (VT {{vt_mu}}), while Costco now uses a forward-looking estimate. With forward-looking equity returns the reserve's modeled {{modeled_return}} would likely be lower, so the objective gap the committee must resolve in March is probably wider than it looks.

## Assumptions and sensitivities

| Assumption | Base | Alternative | Effect on the action |
|---|---|---|---|
| Project 1 operating cases (sales per warehouse, members, openings, margins, capex) | base | low / high | implied {{implied_low}} / {{implied_high}}; no sleeve in any case |
| FY2027 comparable growth: AI-read year-to-date figure ({{ai_value}} for {{ai_weeks}} weeks), Project 1's 5% for the rest | {{comp_used}} | Project 1's 5.0% (AI off) | value {{p1_driver_value}}; no sleeve |
| Terminal growth and terminal ROIC | 2.5% / 12% | 3.5% / 18% (bull) | implied {{bull_implied}}; no sleeve |
| Beta (COST on VT, monthly) | {{beta_60}} (60 months, s.e. {{beta_se}}) | {{beta_36}} (36 months) to {{beta_60}} | required {{required_beta_lo}} to {{required}}; no sleeve |
| Equity risk premium | 4.5% (Project 1) | 4.0% / 5.5% | required {{required_erp_lo}} / {{required_erp_hi}}; no sleeve |
| Allocation inputs (Project 2) | GS2 {{gs2}}; VT 60-month mean {{vt_mu}} | GS2 >= {{breakeven_gs2}} | 75/25 would meet 6.5%; still no Costco |

The action holds in all {{n_runs}} robustness runs (results §7). Costco's 60-month volatility is {{cost_vol}}; owning it at an expected {{implied_base}} would add single-stock risk for less than the T-bill yield.

## What the system cannot establish

- **Whether Costco is mispriced.** About {{tv_share}} of the value is terminal value. The market may be pricing a longer, higher-return growth runway than my cases. The system shows the price does not pay for the risk *on these cash flows*; it does not prove the market wrong.
- **Timing.** Nothing here predicts the next 12 months' price path.
- **Forward returns for the four funds** (see above) and **the AI reader's reliability on future layouts**: it is tested on two real releases and planted errors only.
- **Anything after 30 Nov 2026**, including Q1 FY2027 results on 10 Dec.

## Reversal triggers (checked after every Costco filing and monthly sales release)

| Trigger | Threshold | Action |
|---|---|---|
| Costco price | below about {{entry_price}} (implied return >= required return) | re-run; the allocator may admit a sleeve of up to 10% |
| Costco fundamentals (Q1 FY2027 on 10 Dec, then each quarter) | results that raise the base case enough for the implied return to reach the required return at the market price | re-run within five business days |
| Monthly comparable sales excluding gas and FX (Project 1 trigger) | two readings below 3% | lower the growth path (strengthens "no") |
| Interface or AI guard | any contract rule fails, or the guard rejects two releases in a row | no single-name decisions until fixed; Project 1 driver meanwhile |
| Fund (Project 2 triggers, unchanged) | trailing 12-month return below -10% / -15% | review / stop and re-decide |

## Committee ask

Decline the Costco sleeve today; approve the system for single-name sleeve proposals on the three conditions above; and schedule a re-run after Costco's Q1 FY2027 results and at the March 2027 meeting, where the objective/loss-limit decision from Project 2 is still open.

*Executed output: [`output/results.md`](../output/results.md) · App: `python -m streamlit run app.py` · Data card: [`data-card.md`](data-card.md) · Tests, AI use and the Locked Changed-Input Record: [`validation-and-ai-use.md`](validation-and-ai-use.md)*
