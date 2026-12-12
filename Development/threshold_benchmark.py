"""Walk-forward comparison for the three Dec 10 Vercel thresholds."""
import csv
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
THRESHOLDS = (55.4, 59.4, 62.7)
HORIZON = timedelta(days=3)
TRAINING_WINDOW = timedelta(days=28)


def read_history():
    with (ROOT / "References/vercel-token-volume-by-weights.csv").open(encoding="utf-8-sig") as f:
        return {
            date.fromisoformat(r["date"]): float(r["share_percent"])
            for r in csv.DictReader(f)
            if r["name"] == "Open Weights" and r["metric"] == "tokens" and r["modality"] == "all"
        }


def estimates(history, origin, thresholds=THRESHOLDS):
    ends = [origin - timedelta(days=i) for i in range(TRAINING_WINDOW.days)]
    if any(day - HORIZON not in history or day not in history for day in ends):
        return None
    recent = [history[day] for day in ends]
    projected = [history[origin] + history[day] - history[day - HORIZON] for day in ends]
    return {
        "Persistence": [float(history[origin] > t) for t in thresholds],
        "28-day frequency": [mean(x > t for x in recent) for t in thresholds],
        "Historical 3-day changes": [mean(x > t for x in projected) for t in thresholds],
    }


if __name__ == "__main__":
    history = read_history()
    scores = {}
    origins = []
    for day in sorted(history):
        # The Dec 7 row was provisional at capture and cannot be a scored outcome.
        if day + HORIZON > date(2026, 12, 6) or day + HORIZON not in history:
            continue
        forecasts = estimates(history, day)
        if forecasts is None:
            continue
        origins.append(day)
        outcome = [int(history[day + HORIZON] > t) for t in THRESHOLDS]
        for name, probabilities in forecasts.items():
            family_loss = mean((p - y) ** 2 for p, y in zip(probabilities, outcome))
            scores.setdefault(name, []).append(family_loss)
    print(f"{len(origins)} origins, {origins[0]} to {origins[-1]}")
    for name, losses in scores.items():
        print(name, f"{mean(losses):.4f}")
    print("Dec 7 provisional origin", estimates(history, date(2026, 12, 7)))
