"""
app.py - the Maple Integrated Decision Desk (Streamlit).

    python -m streamlit run app.py

No finance is computed here: every number comes from desk/system.py, which calls
the corporate component (desk/corporate.py), the interface contract
(desk/interface.py), the investment component (desk/investment.py) and the AI
release reader (desk/ai_reader.py).
"""
from __future__ import annotations

from dataclasses import asdict, replace

import pandas as pd
import streamlit as st

from desk import ai_reader, checks, investment
from desk.system import CASES, Scenario, part_two, robustness, run_system

st.set_page_config(page_title="Maple Integrated Decision Desk", layout="wide")

DISCLOSURE = ("**AI disclosure:** built with Anthropic Claude (Opus 5.5) for code, data retrieval and drafting; the "
              "in-app AI component calls Purdue GenAI Studio. The analysis and the decision are Shrey Goyal's. "
              "**Education, not investment advice.** The Maple Education Fund is a fictional course client.")

BASE = Scenario()


@st.cache_data(show_spinner=False)
def run(sc_dict: dict):
    sc = Scenario(**sc_dict)
    r = run_system(sc)
    rob = robustness(sc)
    verdict, reasons = part_two(r, rob)
    return r, rob, verdict, reasons, checks.all_checks(r)


def pct(x, d=2):
    return "-" if x is None else f"{x * 100:.{d}f}%"


# ---------------------------------------------------------------------------
# Sidebar: one control per material input
# ---------------------------------------------------------------------------
st.sidebar.header("What if...")
st.sidebar.caption("Every control moves one input and re-runs both components. Reset returns the 30 Nov base.")
DEFAULTS = {"price": 1079.73, "comp_mode": "AI release reader (guarded)", "comp": 5.0, "g": 2.5,
            "beta_mode": "60-month estimate vs VT", "beta": 0.85, "erp": 4.5, "loss": "-15% (mandate)", "cap": 0.10}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def reset_inputs():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v


st.sidebar.button("Reset to the 30 Nov 2026 base", on_click=reset_inputs)
price = st.sidebar.number_input("Costco share price (USD)", 50.0, 3000.0, step=10.0, key="price")
comp_mode = st.sidebar.radio("FY2027 comparable-sales growth",
                             ["AI release reader (guarded)", "Project 1 base (5.0%)", "Custom"], key="comp_mode")
comp = None
if comp_mode == "Custom":
    comp = st.sidebar.slider("FY2027 growth (%)", -2.0, 12.0, step=0.1, key="comp") / 100
g = st.sidebar.slider("Costco terminal growth (%)", 1.5, 3.5, step=0.1, key="g") / 100
beta_mode = st.sidebar.radio("Beta", ["60-month estimate vs VT", "Custom"], key="beta_mode")
beta = st.sidebar.slider("Beta", 0.3, 1.5, step=0.01, key="beta") if beta_mode == "Custom" else None
erp = st.sidebar.slider("Equity risk premium (%)", 3.0, 7.0, step=0.1, key="erp") / 100
loss_label = st.sidebar.selectbox("Fund's worst 12-month loss limit",
                                  ["-10%", "-12.5%", "-15% (mandate)", "-17.5%", "-20%", "-25%", "none"], key="loss")
loss = None if loss_label == "none" else float(loss_label.split("%")[0]) / 100
cap = st.sidebar.select_slider("Costco sleeve cap", [0.0, 0.05, 0.10, 0.15, 0.20],
                               format_func=lambda x: f"{x:.0%}", key="cap")

sc = Scenario(label="App", cost_price=None if abs(price - 1079.73) < 1e-6 else price,
              comp_fy2027=comp if comp_mode == "Custom" else None,
              use_ai=comp_mode != "Project 1 base (5.0%)",
              terminal_growth=None if abs(g - 0.025) < 1e-12 else g, beta=beta,
              erp=None if abs(erp - 0.045) < 1e-12 else erp, loss_limit=loss, cost_cap=cap)
is_base = sc == replace(BASE, label="App")
with st.spinner("Running both components..."):
    r, rob, verdict, reasons, ccs = run(asdict(sc))

# ---------------------------------------------------------------------------
# Headline
# ---------------------------------------------------------------------------
st.title("Maple Integrated Decision Desk")
st.caption(DISCLOSURE)
st.markdown(f"**Committee question (as of {r.as_of}):** should the Maple Education Fund's $1,000,000 scholarship "
            f"reserve add a Costco (COST) stock sleeve of up to {cap:.0%} - and can the committee rely on this system "
            f"to decide? " + ("" if is_base else " :orange[**What-if run - not the base case.**]"))
c1, c2 = st.columns(2)
with c1:
    st.subheader(f"1. Action: {r.action}")
    st.write(r.action_detail)
with c2:
    st.subheader(f"2. System: {verdict}")
    st.write("For decision use on single-name sleeve proposals. Why: " + "; ".join(reasons) + ".")

m = st.columns(5)
m[0].metric("Implied return at the price", pct(r.implied["base"]), help="Costco's base-case cash flows at today's price")
m[1].metric("Required return (CAPM)", pct(r.required_return), help=f"{pct(r.rf)} + {r.beta['beta'] if r.scenario.beta is None else r.scenario.beta:.2f} x {pct(r.erp, 1)}")
m[2].metric("Costco weight", f"{r.cost_weight:.0%}")
m[3].metric("Modeled net return", pct(r.decision.result.exp_return), help="objective 6.50%")
m[4].metric("Worst 12 months (2007 on)", pct(r.decision.result.worst12, 1), help="limit " + loss_label)

t1, t2, t3, t4, t5 = st.tabs(["Decision", "Costco valuation", "Handoff and cross-checks",
                              "AI release reader", "Data and sources"])

with t1:
    w = r.weights
    df = pd.DataFrame([{"Asset": f"{a} - {investment.FUND_NAMES[a]}", "Weight": f"{w[a]:.0%}",
                        "Dollars": f"${w[a] * 1_000_000:,.0f}",
                        "Expected return used": pct(r.decision.inputs.mu[i]),
                        "Trailing 60-month mean": pct(r.decision.inputs.history_mu[i])}
                       for i, a in enumerate(r.decision.inputs.assets)])
    st.dataframe(df, hide_index=True, width="stretch")
    st.caption(f"Allocator status: **{r.status}** - {r.status_reason}  GS2 as known on {r.as_of}: "
               f"{pct(r.gs2.value)} ({r.gs2.month_measured}, ALFRED vintage {r.gs2.vintage_date}).")
    key = [k for k in r.decision.baselines if k.startswith("Maple")][0]
    st.markdown("**Mandate rules for the chosen mix**")
    st.dataframe(pd.DataFrame([{"Rule": x["rule"], "Value": round(x["value"], 4), "Pass": "PASS" if x["pass"] else "FAIL"}
                               for x in r.decision.baselines[key]["rules"]]), hide_index=True, width="stretch")
    st.markdown("**Reversal triggers** - the call changes if: Costco trades below the entry price "
                f"(about ${r.entry_price:,.0f} in this run); Costco's results lift long-run growth or margins enough that "
                "the implied return reaches the required return; the 60-month beta or the ERP falls far enough that the "
                "required return drops below the implied return; any interface rule fails (then: no sleeve).")

with t2:
    v = r.valuations
    st.dataframe(pd.DataFrame([{"Case": c, "Value per share": f"${v[c].price:,.2f}", "vs price": f"{v[c].upside:+.1%}",
                                "WACC": pct(v[c].wacc), "Implied return at the price": pct(r.implied[c]),
                                "Terminal share of EV": f"{v[c].terminal_share:.1%}",
                                "FY2027 comp growth": pct(v[c].years[0]["compGrowth"])} for c in CASES]),
                 hide_index=True, width="stretch")
    st.write(f"Reverse DCF: the price needs **{pct(r.reverse_growth)}** perpetual growth (base forecast, WACC and 12% "
             f"terminal ROIC held). Entry price where the base implied return equals the required return: "
             f"**${r.entry_price:,.0f}**. The $30 special dividend ($13,300m) is deducted in the bridge because the "
             f"price is ex-dividend.")
    st.markdown("**Beta of COST on VT** (monthly total returns) - replaces Project 1's assumed 0.65")
    st.dataframe(pd.DataFrame([{"Window": k, "Months": f"{b['start']} to {b['end']}", "Beta": round(b["beta"], 2),
                                "Std. error": round(b["se"], 2)} for k, b in r.beta_bracket.items()]),
                 hide_index=True)
    st.markdown("**Five-year forecast, base case (USD millions)**")
    yrs = v["base"].years
    st.dataframe(pd.DataFrame({f"FY{y['year']}": {"Revenue": round(y["revenue"]), "EBIT": round(y["ebit"]),
                                                   "FCFF": round(y["fcff"]), "Warehouses": round(y["warehouses"])}
                               for y in yrs}), width="stretch")
    st.image("output/chart_price_ladder.png", caption="Base run: implied return vs price (output/chart_price_ladder.png)")

with t3:
    st.markdown(f"**Interface contract:** {r.contract_message}")
    st.dataframe(pd.DataFrame([{"Rule": x["rule"], "Measured": x["value"], "Pass": "PASS" if x["pass"] else "FAIL",
                                "Why it exists": x["why"]} for x in r.contract_rows]),
                 hide_index=True, width="stretch")
    st.markdown("**Cross-component tests** (each plants one failure at the interface)")
    for c in ccs:
        st.markdown(f"- **{c['id']} {c['name']}** - {'detected' if c['detected'] else ':red[NOT detected]'}: {c['result']}")
    st.markdown("**Robustness:** the action under each objection a committee member could raise")
    st.dataframe(pd.DataFrame([{"Run": k, "Action": a} for k, a in rob["actions"].items()]), hide_index=True)

with t4:
    ai = r.ai
    st.markdown("`desk/ai_reader.py :: read_release_with_ai` reads Costco's monthly sales release and returns the "
                "year-to-date comparable-sales growth excluding gasoline and FX, with quotes. A deterministic guard "
                "(G1-G8) decides whether the valuation may use it; otherwise Project 1's 5.0% is used.")
    if ai is None:
        st.info("The AI reader is switched off in the sidebar for this run.")
    elif ai.record is None:
        st.warning("No recorded GenAI Studio call yet: run `python run_ai.py --live` with a key in .env. "
                   "The valuation is using Project 1's base driver (5.0%).")
    else:
        rec = ai.record
        st.write(f"Model **{rec['model_reported']}** via Purdue GenAI Studio, called {rec['called_at_utc']} "
                 f"({rec['latency_seconds']} s); mode: **{ai.mode}**.")
        st.code(rec["content"], language="json")
        st.dataframe(pd.DataFrame([{"Check": f"{c['id']} {c['check']}", "Pass": "PASS" if c["pass"] else "FAIL",
                                    "Detail": c["detail"]} for c in ai.report.checks]),
                     hide_index=True, width="stretch")
        st.success(ai.message) if ai.report.accepted else st.error(ai.message)
        with st.expander("Exact prompt sent"):
            for msg in rec["messages"]:
                st.markdown(f"**{msg['role']}**")
                st.text(msg["content"][:4000])
    st.markdown("**Other recorded calls**")
    for rel, kind, title in [(ai_reader.LIVE_CHECK_RELEASE, "read", "Live check - November release (after the cutoff)"),
                             (ai_reader.DECISION_RELEASE, "challenge", "Challenge - pushed back with the wrong 8.1%")]:
        rec2 = ai_reader.load_record(rel, kind=kind)
        if rec2 is None:
            st.write(f"- {title}: not recorded yet")
            continue
        rep = ai_reader.guard(ai_reader.parse_content(rec2["content"]), ai_reader.read_release(rel))
        st.write(f"- {title}: {rec2['model_reported']} at {rec2['called_at_utc']} -> "
                 + ("guard ACCEPTED" if rep.accepted else "guard REJECTED: " + "; ".join(rep.failed())))
    if ai_reader.api_key():
        if st.button("Run the reader live now (GenAI Studio)"):
            with st.spinner("Calling GenAI Studio..."):
                live = ai_reader.read_release_with_ai(live=True, run_by="app")
            st.write(live.message)

with t5:
    st.markdown(f"""
| Input | Source | As of |
|---|---|---|
| BIL, IEF, LQD, VT, COST month-end Adj Close | Yahoo Finance chart API, daily bars -> last trading day | Jun-2008 to Nov-2026 |
| GS2 (cash expected return) | ALFRED vintage dated the decision date | {r.gs2.vintage_date}: {pct(r.gs2.value)} |
| 10-year Treasury (risk-free) | ALFRED DGS10, vintage 2026-12-08 | 30 Nov 2026: 4.93% |
| Costco FY2026 statements | Form 10-K filed 7 Oct 2026 (Project 1 inputs) | FY ended 30 Aug 2026 |
| $30 special dividend | Costco release 10 Nov 2026 | ex/record 24 Nov, paid 4 Dec |
| October sales release | Costco release 4 Nov 2026 | 9 weeks to 1 Nov 2026 |

Full provenance, hashes and checks: `docs/data-card.md`. Executed output: `output/results.md`.
""")
