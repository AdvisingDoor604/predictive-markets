# Week 1 specification

| Deliverable | Acceptance check |
|---|---|
| Ten registered questions | Record exact wording, source, baseline, observation window and deadline before the first forecast. Retain the with-audio leaderboard snapshot and the dated Vercel observations. |
| Collection workflow | Inspect each source manually before scheduling. Normalize evidence with source URL, publication or observation time, retrieval time and a stable ID. Replay an unchanged response and verify that it adds no duplicate facts. Check the Artificial Analysis quota with its saved credential. |
| Five n8n Data Tables | Companies, Evidence, Questions, Predictions and Outcomes support a trace from an outcome through each timestamped forecast to its original evidence. |
| Forecasting workflow | Rotate OpenAI, Claude and Gemini through quantitative, fundamental and critical roles. Check a quantitative calculation, blind each role to prices and peer estimates, validate evidence IDs and reject future evidence. Append revisions, abstentions and hourly carry-forwards. Carlos enters his own forecasts separately. |
| Review and activation | Show Carlos the baseline register and an execution screenshot from a successful manual collection run. Record approval before enabling schedules. |
| Evaluation workflow and review sheet | Resolve against the named authority or mark unresolved. Verify Brier against a known case (0.8 and yes gives 0.04). Compare at equal lead time, weighting P01–P03 together as one family. For listed contracts use contemporaneous executable quotes, fees and actual settlement payouts. |
| Analyst review workbook | Give all ten questions a readable overview and linked details with the deadline, role forecasts, probability spread, reasoning, update conditions and authoritative source. Show common-family coverage beside Brier scores. Preserve the independent forecast log and its input validation. |

## Friday evidence capture

The one-shot local capture requests the Vercel weight-class feed and the public With Audio leaderboard in parallel. The default token date is December 10. Use a fresh archive name for each observation around 10 a.m. ET on December 11.

```powershell
python Development/deadline_capture.py capture References/friday-deadline.zip
python Development/deadline_capture.py verify References/friday-deadline.zip
python Development/deadline_capture.py threshold-draft References/friday-deadline.zip
```

Verification reparses the saved HTTP response bodies and checks their SHA-256 hashes. Inspect each source's request interval, cache headers, reported date and extracted value. A partial capture keeps the other source and returns a failure status. A capture on the wrong day or before the deadline cannot generate a closing threshold draft. A late capture retains its actual timestamp. It needs independent evidence of the deadline value before it can settle anything.

The threshold draft uses the Evidence table columns. After review establishes the value at the deadline, a row marked `Reviewed settlement` with `observed` equal to the registered deadline can enter evaluation. Keep its actual `retrieved` time and underlying receipt. One shared `P01-P03` row supplies the open share as a decimal string for all three strict comparisons. For P04 inspect the publisher's rank column, mode and creator. Any eventual fractional exchange payout belongs in the separate paper ledger.

## Week 1 timed drafts

Collection uses the top of each hour and independent forecasting uses five minutes past, December 8 through 12 Eastern. The forecast fetches its own public inputs. The two reviews are Friday December 11 at 10:05 a.m. and Sunday December 13 at 12:05 a.m., after the registered deadlines. A reviewed outcome can arrive later, so manual evaluation remains available. The calendar guard checks the execution time before data-table or provider work. The cron strings omit a year because the installed n8n scheduler accepts at most six fields. If left published next December, the trigger can wake the workflow but the guard returns zero items. The manual branches bypass the calendar guard for replay. Activation remains with Carlos. The collector's regular top-of-hour poll and the separate Friday raw archive are distinct operations.

## Context evidence

The collection workflow monitors OpenRouter usage, the Arena dataset revision, Hugging Face model cards, GitHub SDK releases, OpenAI News, Google AI Blog, Anthropic News and the LiveBench coding results hourly. It checks independent technology news at Eastern hours divisible by three and arXiv at hours divisible by six. The manual trigger uses the same cadence. The rehearsal fixed the hour to midnight to exercise every feed in one run.

Context observations go to Evidence without a question ID. They carry a dated fact and a source URL. The core and context branches record each source's observation count and any parsing or HTTP error in the execution. One failed source leaves the other observations eligible for insertion. Week 1 analyst packets still use their question-specific primary sources. LiveBench release discovery follows the publisher's versioned web reader and should be rechecked if that reader changes.

## Hourly recovery

Keep the provisional token share in the question packet. Before the target day, use the preceding completed Eastern day for the historical changes and lead time. During the target day, leave the historical calculation empty and retain the provisional observation for analyst review. A same-hour retry may use a validated receipt already saved in that hour even if the source fails again. The retry records which packets it reused and which live sources failed.

## Paper fee scenarios

Use the frozen ledger with `python Development/paper_returns.py fee-scenarios Deliverables/paper-entries-dec7.json NEW-FEE-REPORT.json`. The report includes the applicable public series and event checks, one-fill Decimal arithmetic and both published balance grids. The two totals are scenario estimates. The archived PDF and the current rounding guide have different rounding precision. The final mark requires the official payout and the selected scenario or verified entry-specific fee.
