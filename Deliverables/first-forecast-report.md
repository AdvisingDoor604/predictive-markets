# First independent forecast round

All ten frozen questions are registered in hosted n8n. Predictions contains 30 unique question/role records: 27 probabilities and three abstentions. Each role received the same dated source packet, its assigned methodology, and no market prices or peer estimates. The decision times varied by role during recovery. Use the per-record timestamps for lead-time scoring.

| Event | Quantitative · GPT-6.2 Sol | Fundamental · Claude Haiku 5.5 | Critical · Gemini 3.5 Flash-Lite | Available-role mean (n) |
|---|---:|---:|---:|---:|
| P01 · Open weights >55.4% | 82.1% | 78.0% | 82.0% | 80.7% (3) |
| P02 · Open weights >59.4% | 67.9% | 62.0% | 68.0% | 66.0% (3) |
| P03 · Open weights >62.7% | 35.7% | 35.0% | 36.0% | 35.6% (3) |
| P04 · Alibaba ranks first | 38.0% | 35.0% | 45.0% | 39.3% (3) |
| P05 · OpenAI request share rises | 62.0% | 60.0% | 57.0% | 59.7% (3) |
| P06 · Anthropic spend share rises | 51.0% | 45.0% | 35.0% | 43.7% (3) |
| P07 · OpenAI public API release | Abstain | 15.0% | 15.0% | 15.0% (2) |
| P08 · Claude public API release | Abstain | 12.0% | 15.0% | 13.5% (2) |
| P09 · Gemini public API release | Abstain | 20.0% | 15.0% | 17.5% (2) |
| P10 · With-audio top rank changes | 46.0% | 30.0% | 45.0% | 40.3% (3) |

## Interpretation

The three share thresholds concern one underlying observation. The quantitative probabilities reproduce 23, 19 and 10 exceedances out of 28 overlapping historical changes. All roles saw those same counts. Agreement here has a common source. The quantitative role abstained on the three model releases because the packet supplied no historical release frequency for the forecast horizon. Their means therefore use two judgments.

The largest spreads are 16 percentage points for Anthropic spend and for a change in the with-audio leader. Its opening 41.1879% was the lowest of the seven recent daily readings in the packet. Fifteen of the 28 overlapping historical five-day changes were positive. A rebound and continued weakness lead to different conclusions from that same evidence. The video packet contains a single rank snapshot and no observed rank-transition rate.

## Verification and provenance

- Read both hosted tables back. Checked frozen question fields, ten unique records per role, probability bounds, threshold ordering, abstentions and the question-specific evidence IDs. Replayed the round with 30 existing records. All three provider branches skipped and no new forecast rows were created. [Hosted replay #23](https://mottled-auk.pikapod.net/workflow/oWJeduEsha6NgWr7/executions/23)
- Claude's first nine-answer batch was rejected and archived. The first complete ten-answer Claude batch was saved in execution 16. OpenAI's ten were saved in execution 17. Gemini's original ten-answer array from execution 22 was validated and appended through the hosted table interface. Preserved its run timestamps and response values. Updated the hosted parser to accept either a top-level array or an object with a forecasts array. Replayed both forms against the original Gemini answers and verified a nine-answer batch fails validation.
- [Hosted Questions table](https://mottled-auk.pikapod.net/projects/jkQODpQg8AU0HNrC/datatables/NF7amdLOEdKU6WHz) · [Hosted Predictions table](https://mottled-auk.pikapod.net/projects/jkQODpQg8AU0HNrC/datatables/NS0TzMQu3yN5XCno) · [Complete readback with arguments, evidence IDs and update conditions](first-forecast-results.json) · [Blinded input packet and source URLs](first-forecast-inputs.json)

