"""Freeze and verify the Week 1 historical benchmarks for Vercel provider shares."""
import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "References/dec8-lab-history.json"
OUTPUT = ROOT / "Deliverables/provider-share-benchmarks.json"
ORIGIN = date(2026,12,7)
TARGET = date(2026,12,11)
DAY = timedelta(days=1)
RULES = {"P05":("openai","requests",Decimal("14.5067")), "P06":("anthropic","spend",Decimal("41.1879"))}


def read_source():
    raw = SOURCE.read_bytes()
    payload = json.loads(raw,parse_float=Decimal)
    expected = "https://vercel.com/api/ai/leaderboard-export?dataset=labs&from=2026-09-01&to=2026-12-07"
    if payload["source"] != expected:
        raise ValueError("Unexpected source or date range")
    series = {q:{} for q in RULES}
    keys = {(name,metric):q for q,(name,metric,_) in RULES.items()}
    for row in payload["rows"]:
        q = keys[row["name"],row["metric"]]
        d = date.fromisoformat(row["date"])
        v = Decimal(row["share_percent"])
        if (row["group"]!="lab" or row["modality"]!="all" or d in series[q] or
                not v.is_finite() or not 0<=v<=100 or not date(2026,9,1)<=d<=ORIGIN):
            raise ValueError("Invalid daily share")
        series[q][d]=v
    for q,points in series.items():
        if len(points)!=(ORIGIN-date(2026,9,1)).days+1:
            raise ValueError("Incomplete daily history for "+q)
    return series,payload["retrieved"],sha256(raw).hexdigest()


def counts(history,origin,threshold):
    current = history[origin]
    # All changes end on or before the origin. The target is four calendar days later.
    return sum(current + history[origin-i*DAY] - history[origin-(i+4)*DAY] > threshold for i in range(28))


def build(recorded):
    series,retrieved,digest = read_source()
    stamp = datetime.fromisoformat(recorded)
    if stamp.utcoffset() is None or stamp < datetime.fromisoformat(retrieved):
        raise ValueError("Benchmark predates its source")
    report=dict(asOf=recorded,sourceRetrieved=retrieved,source="References/dec8-lab-history.json",
                sourceSHA256=digest,targetDay=str(TARGET),originDay=str(ORIGIN),
                method="Add each of 28 trailing four-day percentage-point changes to the Dec 7 share. Count projections strictly above the registered Dec 6 share.",
                questions={})
    for q,points in series.items():
        _,_,anchor=RULES[q]
        count=counts(points,ORIGIN,anchor)
        report["questions"][q]=dict(latestShare=str(points[ORIGIN]),frozenAnchor=str(anchor),
                                    exceedances=count,trials=28,probability=count/28)
    return report


def verified_benchmarks():
    record=json.loads(OUTPUT.read_text())
    if record!=build(record["asOf"]):
        raise ValueError("Frozen provider benchmarks differ from their source or calculation")
    return record


def historical_check():
    series,_,_=read_source()
    results={}
    for q,history in series.items():
        origins=[d for d in sorted(history) if d.weekday()==0 and d-31*DAY in history and d+4*DAY<=ORIGIN]
        rows=[]
        for d in origins:
            anchor=history[d-DAY]
            y=int(history[d+4*DAY]>anchor)
            estimates={"historical":counts(history,d,anchor)/28,"persistence":int(history[d]>anchor),"neutral":0.5}
            rows.append(dict(origin=str(d),actual=y,probabilities=estimates))
        results[q]=dict(weeklyOrigins=len(rows),yes=sum(r["actual"] for r in rows),rows=rows,
                        brier={m:mean((r["probabilities"][m]-r["actual"])**2 for r in rows) for m in estimates})
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["freeze","verify","historical-check"])
    action=p.parse_args().action
    if action=="freeze":
        record=build(datetime.now(timezone.utc).isoformat())
        with OUTPUT.open("x",encoding="utf-8") as out:
            json.dump(record,out,indent=2)
            out.write("\n")
    elif action=="verify":
        record=verified_benchmarks()
    else:
        record=historical_check()
    print(json.dumps(record,indent=2))
