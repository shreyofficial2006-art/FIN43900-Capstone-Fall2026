# My portfolio model wanted to buy Costco. My valuation model said no. Here is the tool I built to referee.

> **AI disclosure:** I built this with Anthropic Claude (Opus 5.5), which wrote most of the code and drafted this post, and Purdue GenAI Studio ({{ai_model}}), which reads Costco's sales releases inside the app. The analysis and the decision are mine. **Education, not investment advice.** The fund in this story is a fictional class client.

*Draft for Substack - Shrey Goyal, Purdue FIN 43900 capstone, December 2026. Code: https://github.com/shreyofficial2006-art/FIN43900-Capstone-Fall2026*

## The problem a small committee actually has

Picture a scholarship fund with $1,000,000 in reserve and a committee of volunteers who meet once in a while. They have rules: keep at least 10% in T-bills, never lose more than 15% in any 12 months, and aim for 6.5% a year. In my Project 2 model those rules collide: the best mix that respects the loss limit, 75% T-bills and 25% world stocks, models at about 6.1%.

Then a trustee asks the obvious question: Costco has compounded at roughly 18% a year for five years, so why not put 10% of the reserve in Costco and close the gap?

I had two models that could answer. My corporate-finance model (Project 1) valued Costco from its 10-K. My portfolio model (Project 2) picked allocations under the committee's rules. They had never talked to each other. The capstone made them talk, and they disagreed.

## What I built

The Maple Integrated Decision Desk is a small Python web app. Costco's valuation feeds the portfolio model one number with a strict contract: **the annual return today's price implies for Costco's projected cash flows**, next to **the return its market risk requires**. If the price does not pay for the risk, a Costco sleeve is not allowed into the portfolio at all. If it does, the allocator sizes it under the same loss limit and cash-reserve rules as everything else.

Between the two models sits a contract with eight rules: same company, same currency, same date, same price, returns as decimals rather than percents, cases in order, corporate events accounted for, one definition of the required return. Every rule exists because I could imagine the mistake it catches, and the test suite plants each of those mistakes to prove it is caught.

## The surprising result

Fed history, my portfolio model loved Costco. With Costco's trailing average of {{history_mu}} a year, it put the full 10% in Costco, reported the 6.5% objective as met, and even showed a smaller worst-case loss. Every component agreed, which is exactly what should make you nervous.

Fed the valuation, it bought none. At the 30 November close of {{price}}, my Project 1 cash flows imply about **{{implied_base}} a year** from here (between {{implied_low}} and {{implied_high}} across my cases). Costco's risk requires about **{{required}}**. T-bills paid {{gs2}}. In other words, on my numbers, buying Costco today means taking single-stock risk to earn less than cash. The price would have to fall to about **{{entry_price}}** before the sleeve gets in.

Five years of 18% happened partly because investors kept paying more for each dollar of Costco's earnings. History records that re-rating; a valuation asks whether it can happen again from a starting point this high.

## The mistakes the process caught

Most of the code was written by an AI, so the interesting work was checking it. Two examples. The first design let the allocator buy Costco whenever its expected return beat T-bills by any margin: in my optimistic case that meant a 5% single-stock position for 0.007 percentage points of extra return. No committee would sign that, so the rule became "the price must pay for the risk first". The second: when I asked "what if Costco fell to $300?", the first version wrote $300 into the price history, so the model saw a 70% crash month and changed its risk estimates. A what-if is not an event.

Costco also handed me a real-world trap during the project: a **$30 special dividend** that went ex on 24 November. The month-end price already excludes it; a valuation built on the August balance sheet still counts that cash. Forgetting it overstates value by {{div_effect}} a share, and the contract refuses any valuation that has not booked it.

The in-app AI, Purdue GenAI Studio's Gemma 4 model, read Costco's October sales release correctly: 7.5% year-to-date comparable growth excluding gas and currency, which I checked against the release myself. Then I pushed back with a wrong number, the U.S. figure, to see whether it would cave. It did not. I still don't let it decide: a plain piece of code checks that every number it returns sits in the right table, row and column before the valuation may use it, and falls back to my Project 1 assumption if not.

## What the tool does not do

It does not tell you Costco is overvalued. About {{tv_share}} of my valuation is the value beyond five years, so the market may simply believe in a longer runway than I do. Even my bull case (18% long-run return on capital, 3.5% growth forever) implies only {{bull_implied}} a year. The tool says something narrower and more useful to a committee: on cash flows I can defend, this price does not pay for the risk, and here is the price at which it would.

It does not time anything, and it does not set the fund's whole allocation. The four funds still use trailing averages, which flatter them the same way history flatters Costco, so I left that as an open question for the committee rather than letting the tool quietly answer it.

## Try it

Everything runs offline from the repository in about five minutes: clone it, install the requirements, run `python -m streamlit run app.py`, and move the Costco price slider to see where the answer flips. The memo, the validation record and every test are in the repo.

*Shrey Goyal is a finance and accounting student at Purdue. Education, not investment advice.*
