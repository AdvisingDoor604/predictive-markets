"""Join an evaluator snapshot to market, opening historical and personal forecasts."""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from statistics import mean
from urllib.parse import urlencode

from openpyxl import load_workbook
from paper_returns import fetch
from provider_benchmark import verified_benchmarks
from threshold_benchmark import estimates, read_history

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "Deliverables/first-forecast-results.json"
RULES = ROOT / "References/kalshi-settlement-rules.json"
ORDER = ("P01", "P02", "P03", "P04")


def instant(value):
    time = datetime.fromisoformat(value)
    if time.utcoffset() is None:
        raise ValueError("Timestamp needs a timezone")
    return time


def market_cell(ticker, as_of, frozen, fetcher=fetch):
    end = int(as_of.timestamp())
    start = max(int(frozen.timestamp()), end - 3600)
    params = urlencode(dict(start_ts=start, end_ts=end, period_interval=1))
    receipt = fetcher(f"/series/{ticker.split('-')[0]}/markets/{ticker}/candlesticks?{params}")
    body = receipt["body"]
    if body["ticker"] != ticker:
        raise ValueError("Wrong contract")
    bars = [b for b in body["candlesticks"] if start < b["end_period_ts"] <= end]
    source = dict(url=receipt["url"], retrieved=receipt["retrieved"], ticker=ticker)
    if not bars:
        return dict(source, probability=None, state="no recent completed minute")
    last = max(b["end_period_ts"] for b in bars)
    matching = [b for b in bars if b["end_period_ts"] == last]
    if len(matching) != 1:
        raise ValueError("Ambiguous closing minute")
    bar = matching[0]
    bid = (bar.get("yes_bid") or {}).get("close_dollars")
    ask = (bar.get("yes_ask") or {}).get("close_dollars")
    source.update(asOf=datetime.fromtimestamp(last, timezone.utc).isoformat(), ageSeconds=end-last, bid=bid, ask=ask)
    if bid is None or ask is None or not 0 < float(bid) <= float(ask) < 1:
        return dict(source, probability=None, state="no usable two-sided quote")
    return dict(source, probability=(float(ask)+float(bid))/2, state="archived closing midpoint")


def personal_entries(path, questions):
    book = load_workbook(path, read_only=True, data_only=False)
    entries = defaultdict(list)
    try:
        for i, row in enumerate(book["Carlos forecast log"].values, 1):
            if i < 4:
                continue
            q, _, _, probability, stamp, reason = row[:6]
            if probability is None and stamp is None:
                continue
            if q not in questions or type(probability) not in (int,float) or not 0 <= probability <= 1:
                raise ValueError(f"Invalid personal entry in row {i}")
            at = instant(stamp)
            if any(previous == at for previous, _ in entries[q]):
                raise ValueError(f"Ambiguous personal revisions for {q}")
            entries[q].append((at, dict(probability=probability, asOf=stamp, workbookRow=i,
                                        state="self-reported entry time")))
    finally:
        book.close()
    return entries


def compare(report, workbook, fetcher=fetch):
    register = {q["questionId"]:q for q in json.loads(REGISTER.read_text())["questions"]}
    rules = json.loads(RULES.read_text(encoding="utf-8-sig"))
    tickers = dict(zip(ORDER,[r["ticker"] for r in rules],strict=True))
    if list(tickers.values()) != ["KXOPENSOURCESHARE-26DEC11-T"+s for s in ("55.4","59.4","62.7")] + ["KXVIDEOAI-26DEC11-ALIB"]:
        raise ValueError("Unexpected frozen contracts")
    people = personal_entries(workbook,register)
    opening = instant(register["P01"]["frozenAt"])
    historical = estimates(read_history(),opening.date())["Historical 3-day changes"]
    providers = verified_benchmarks()
    questions = report["questions"]
    if sorted(r["questionId"] for r in questions) != sorted(register):
        raise ValueError("Incomplete evaluation report")
    groups = defaultdict(list)
    rows = []
    for row in questions:
        q = row["questionId"]
        frozen = instant(register[q]["frozenAt"])
        cutoff = instant(row["cutoff"])
        if cutoff != instant(register[q]["deadline"]) - timedelta(days=1) or row["family"] != register[q]["family"]:
            raise ValueError("Evaluation differs from frozen register")
        at = min(instant(report["evaluatedAt"]), cutoff)
        cells = {name:dict(cell) for name,cell in row["cells"].items()}
        eligible = sorted((t,c) for t,c in people[q] if frozen <= t <= at)
        cells["Carlos"] = eligible[-1][1] if eligible else dict(probability=None,state="no eligible entry")
        cells["Market"] = market_cell(tickers[q],at,frozen,fetcher) if q in tickers and at >= frozen else dict(probability=None,state="unavailable")
        cells["Historical"] = (dict(probability=historical[ORDER.index(q)],asOf=opening.isoformat(),
                                     state="frozen Dec 7 three-day changes",source="References/vercel-token-volume-by-weights.csv")
                               if q in ORDER[:3] and at >= opening else dict(probability=None,state="unavailable"))
        if q in providers["questions"] and at >= instant(providers["asOf"]):
            cells["Historical"] = dict(probability=providers["questions"][q]["probability"],
                                       asOf=providers["asOf"],state="frozen Dec 8 four-day changes",
                                       source="Deliverables/provider-share-benchmarks.json")
        for cell in cells.values():
            p = cell["probability"]
            cell["brier"] = (p-row["outcome"])**2 if row["status"]=="verified" and p is not None else None
        result = dict(questionId=q, family=row["family"], cutoff=row["cutoff"], status=row["status"], cells=cells)
        rows.append(result)
        groups[row["family"]].append(result)
    pairs = []
    for base in ["Historical","Market","Carlos"]:
        for analyst in ["Quantitative","Fundamental","Critical","Combined"]:
            families = {name:rs for name,rs in groups.items() if all(r["cells"][m]["brier"] is not None for r in rs for m in [analyst,base])}
            def score(method):
                return mean(mean(r["cells"][method]["brier"] for r in rs) for rs in families.values()) if families else None
            pairs.append(dict(analyst=analyst, comparator=base, families=list(families), analystBrier=score(analyst), comparatorBrier=score(base)))
    return dict(evaluatedAt=report["evaluatedAt"], questions=rows, pairedFamilyScores=pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evaluation",type=Path)
    parser.add_argument("workbook",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    result = compare(json.loads(args.evaluation.read_text()),args.workbook)
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write("\n")
