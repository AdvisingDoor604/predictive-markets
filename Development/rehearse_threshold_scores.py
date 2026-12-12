"""Replay established historical rules against official exchange outcomes, by event day."""
from datetime import date
import json
from pathlib import Path
from statistics import mean
from threshold_benchmark import HORIZON, estimates, read_history

root = Path(__file__).resolve().parents[1]
audit = json.loads((root/"Deliverables/settlement-crosscheck.json").read_text())
history = read_history()
scores = []
for event in audit["families"]:
    day = date.fromisoformat(event["observation_day"])
    origin = day-HORIZON
    checks = event["checks"]
    if any(c["check"] == "unverified" for c in checks):
        raise ValueError("Incomplete official event " + event["event"])
    forecasts = estimates(history,origin,[float(c["strike"]) for c in checks])
    if forecasts is None:
        raise ValueError("Incomplete training history at "+str(origin))
    outcomes = [int(c["exchange_result"] == "yes") for c in checks]
    forecasts["Always NO"] = [0.0]*len(checks)
    forecasts["Neutral 50%"] = [0.5]*len(checks)
    loss = {method:mean((p-y)**2 for p,y in zip(ps,outcomes,strict=True)) for method,ps in forecasts.items()}
    scores.append((day,origin,len(checks),sum(outcomes),loss))
methods = list(scores[0][-1])
lines = ["# Historical rehearsal against settled contracts","",
         "Seven daily open-weight shares underlie the 63 listed contracts. The later Vercel data vintage reproduces each official binary result. Each daily family receives equal weight in the scores below.","",
         "| Decided from data through | Target day | YES / contracts | Persistence | 28-day frequency | Historical 3-day changes | Always NO | Neutral 50% |",
         "|---|---|---:|---:|---:|---:|---:|---:|"]
for day,origin,n,yes,loss in scores:
    lines.append(f"| {origin} | {day} | {yes}/{n} | "+" | ".join(f"{loss[m]:.4f}" for m in methods)+" |")
lines.extend(["| **Mean family Brier** | | | "+" | ".join(f"**{mean(row[-1][m] for row in scores):.4f}**" for m in methods)+" |","",
    "Only 10 of 63 contracts settled YES. The unconditional NO control beats all three project rules on this short window. NO and neutral 50% were added as retrospective diagnostic controls after examining the outcomes. Neither establishes a prospective advantage.","",
    "Lower scores are better. Each rule uses only dated rows through the simulated origin, three calendar days before the target. The strike levels come from the historical contract definitions. The chart archive was collected later and the study does not establish when those strikes became tradable. These are retrospective scores with overlapping training windows. The review supplies neither timestamped historical forecasts nor a profit estimate.","",
    "The historical comparison uses the seven contiguous completed target days ending December 6. The three rules were already implemented in the project before this cross-check. The numbers can be reproduced from the archived chart CSV and the contract-level audit below.","",
    "[Contract-level exchange results and dated source URLs](settlement-crosscheck.json) · [Vercel chart history, CC BY 4.0](../References/vercel-token-volume-by-weights.csv)"])
(root/"Deliverables/settlement-rehearsal.md").write_text("\n".join(lines)+"\n",encoding="utf-8",newline="\n")
