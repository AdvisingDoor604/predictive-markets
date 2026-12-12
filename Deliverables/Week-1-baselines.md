# Week 1 opening baselines

Register frozen **2026-12-07T22:11:27-05:00** (Eastern time). The P07–P09 release window begins at this instant. All times below are Eastern.

| ID | Outcome being forecast | Verified opening observation | Settlement authority |
|---|---|---|---|
| P01 | Dec 10 open-weight token share >55.4% | Dec 7 snapshot **61.333%**, above threshold. Dec 6 completed day **64.0415%**. | [Vercel Token Volume, Group by Weights][v] |
| P02 | Same share >59.4% | Dec 7 **61.333%**, above threshold. Dec 6 **64.0415%**. | [Vercel][v] |
| P03 | Same share >62.7% | Dec 7 **61.333%**, below threshold. Dec 6 **64.0415%**. | [Vercel][v] |
| P04 | Alibaba ranks first in text-to-video with audio | **No at opening**. Wan 3.0 ranked **2nd**, behind Utopai X. Both displayed Elo 1172. | [Artificial Analysis With Audio][aa] under [Kalshi event rules][k] |
| P05 | OpenAI Dec 11 request share exceeds Dec 6 | **14.5067%** of requests on Dec 6, all modalities. | [Vercel labs export][labs] |
| P06 | Anthropic Dec 11 spending share exceeds Dec 6 | **41.1879%** of spend on Dec 6, all modalities. | [Vercel labs export][labs] |
| P07 | OpenAI releases a new named general-purpose public API model | **0 qualifying releases since opening**. GPT-6.2 Astra and Sol were already available Nov 17. The Dec 6 entry covers the Java SDK. | [OpenAI API changelog][o] |
| P08 | Anthropic releases a new named Claude public API model | **0 since opening**. Claude Fable 5.2 was already on the Claude API Nov 9. Mythos 5.2 was announced with restricted access. The Dec 4 entry covers file checks. | [Claude Platform release notes][c] |
| P09 | Google releases a new named Gemini public API model | **0 since opening**. Gemini 4 Live was already on the Live API Dec 2. The Dec 4 entry covers caching. | [Gemini API changelog][g] |
| P10 | The set of first-ranked with-audio models changes | Opening set **{Utopai X}** (Utopai Studios). The published rank column assigns only Utopai X rank 1. | [Artificial Analysis With Audio][aa] |

## Observation and settlement

- P01–P04 resolve Dec 11 at 10 a.m. For P01–P03 use the Dec 10 token-volume row and score the three thresholds as one event family. The Dec 7 reading was available at 10:10 p.m. that evening and may be revised. [Original chart CSV, Vercel, CC BY 4.0](../References/vercel-token-volume-by-weights.csv)
- The video snapshot was taken at 10:05 p.m. Dec 7 with With Audio explicitly selected, Overall category, all weights. Use published ranks for P10 and Kalshi's tie and payout rules for P04. [Opening leaderboard screenshot](../References/with-audio-opening.png)
- P05–P10 close Dec 12 at 11:59 p.m. Use strict increases for P05–P06. P07–P09 count first documented public API availability of a newly named qualifying model after the freeze. Check against the saved catalogs and release histories. If timing or settlement evidence is insufficient, mark unresolved. [Opening source archive](../References/opening-release-inventories)
- Kalshi YES bids/offers from the earlier Dec 7 collection were 69/76¢ (P01), 46/55¢ (P02), 27/37¢ (P03) and 17/23¢ (P04). [Timestamped records](collection-run.json)

[v]: https://vercel.com/ai-gateway/leaderboards/models?group=weights
[aa]: https://artificialanalysis.ai/video/leaderboard/text-to-video
[k]: https://external-api.kalshi.com/trade-api/v2/events/KXVIDEOAI-26DEC11?with_nested_markets=true
[labs]: https://vercel.com/api/ai/leaderboard-export?dataset=labs&from=2026-12-06&to=2026-12-06
[o]: https://developers.openai.com/api/docs/changelog
[c]: https://platform.claude.com/docs/en/release-notes/overview
[g]: https://aistudio.google.com/docs/changelog
