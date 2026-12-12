# How much does today's share tell us about three days from now?

The Dec 7 opening share cleared two of the three thresholds. Over the preceding history, treating the current side of each threshold as certain gave a mean Brier score of **0.2500**. Allowing the share to move by amounts observed over previous three-day periods gave **0.1792**. Lower scores are better.

| Forecasting rule | Mean family Brier | Dec 10 >55.4% | >59.4% | >62.7% |
|---|---:|---:|---:|---:|
| Keep today's side of each threshold with certainty | 0.2500 | 100% | 100% | 0% |
| Fraction of the past 28 daily shares above each threshold | 0.1895 | 92.9% | 85.7% | 71.4% |
| Apply the past 28 three-day changes to today's share | 0.1792 | 82.1% | 67.9% | 35.7% |

For each of 56 daily origins from Oct 9 through Dec 3, compute the three forecasts using data through that origin. Compare them with the observed share exactly three calendar days later. Average the three squared errors within each origin, then average across origins. Each forecast vector respects the nesting of the thresholds. The displayed Dec 10 estimates use the frozen Dec 7 reading of 61.333%. They are calculation benchmarks for the analyst workflow.

The export was downloaded Dec 7. Historical values may include revisions unavailable at the original forecast times. Consecutive origins share much of the same data. The thresholds come from this week's contracts and the 28-day window is an analyst choice. The prospective test is the timestamped Week 1 forecast against the official observation. [Vercel chart export, CC BY 4.0](../References/vercel-token-volume-by-weights.csv) · [Reproduce the calculations](../Development/threshold_benchmark.py)

## Settlement check

Kalshi specifies the Dec 10 value as displayed at **10 a.m. ET on Dec 11**. Capture the chart at the observation time and retain Kalshi's final settlement separately. A subsequent data revision or the contract's expected expiration timestamp can differ from that observation. If a rounded display and a more precise feed fall on different sides of a threshold, retain both and defer contract settlement to Kalshi.

For video, Kalshi applies the publisher's tie-break first. If multiple candidates remain tied for the rank, its rules divide the contract payout among the tied candidates and round down. Preserve the published rank, tie membership and actual settlement payout separately. The approved P10 compares the set of models ranked first. [Four archived contract records with primary and secondary rules](../References/kalshi-settlement-rules.json)
