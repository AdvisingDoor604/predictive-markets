# Predictive Markets

A paper-only experiment in forecasting short-term AI industry events and scoring the forecasts honestly. Questions are tied to public data (Vercel and OpenRouter usage, Artificial Analysis rankings, lab release pages) and to Kalshi contract rules.

No money was traded. The point is the pipeline: collect evidence, freeze the question, record a forecast with a timestamp, then score it against the real outcome.

## How it works

1. **Collect.** An n8n workflow pulls public sources, validates and timestamps each observation, and saves it as evidence. Running it twice inserts zero duplicates.
2. **Freeze.** Ten binary questions were frozen on Dec 7, 2026, each with an exact rule, deadline and opening baseline ([Week-1-baselines.md](Deliverables/Week-1-baselines.md)).
3. **Forecast.** Three LLMs (OpenAI, Claude, Gemini) each forecast every question without seeing the market price or each other. Each one plays a different role: quantitative, fundamental or critical. They may abstain. The opening round logged 30 rows with three abstentions.
4. **Score.** An evaluator computes Brier scores at a fixed cutoff. It handles abstentions, rows inserted after the cutoff, missing outcomes and question families.

![Collection run](Deliverables/collection-run.png)

## Backtest against settled contracts

I checked three simple rules against 63 already-settled Kalshi contracts on daily open-weight token share. Each rule used only data dated three days before the target. Lower is better.

| Rule | Mean Brier |
|---|---:|
| Persistence | 0.381 |
| 28-day frequency | 0.271 |
| Historical 3-day changes | 0.221 |
| Neutral 50% | 0.250 |
| Always NO | 0.159 |

Always NO won. Only 10 of the 63 contracts settled YES, so a short window like this rewards betting against change. I added the always-NO and 50% controls after seeing the outcomes, so they are diagnostics, not a strategy. The full table and caveats are in [settlement-rehearsal.md](Deliverables/settlement-rehearsal.md).

## Run the tests

```
cd Development
python -m pytest -q *_test.py     # 13 tests
node --test *.test.cjs            # 7 tests
```

The n8n workflows (`collection.json`, `first-forecast.json`, `hourly-forecast.json`, `evaluation.json`) can be imported into n8n. API credentials are removed, so you'd add your own.

## Files

| Path | Contents |
|---|---|
| `Development/SPEC.md` | Question rules and scoring design |
| `Development/*.json` | n8n workflows |
| `Development/evaluate.cjs`, `carry_forward.cjs`, `hourly_*.js` | Scoring and hourly carry-forward logic |
| `Development/*.py` | Backtests, settlement audits, review workbook builder |
| `Deliverables/` | Run outputs, baselines, backtest report |
| `References/` | Vercel chart export (CC BY 4.0), Kalshi rules snapshot |

## Limits

- One week of questions. No prospective evidence that any method beats the market.
- Hourly scheduled runs were never turned on, so long-run reliability is unverified.
- Agreement between models isn't treated as evidence.

Built by Carlos Rinaldi-Rivera, December 2026.
