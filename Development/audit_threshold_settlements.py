"""Compare official settled Kalshi threshold results with the later Vercel chart vintage."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
BASE = "https://external-api.kalshi.com/trade-api/v2"
WEIGHTS = "https://vercel.com/api/ai/v5/gateway-model-leaderboard?groupBy=weightClass"
D = Decimal


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": "PredictiveMarkets-PaperReview/1.0"}), timeout=30) as response:
        body = json.load(response, parse_float=Decimal)
    return {"url": url, "retrieved": datetime.now(timezone.utc).isoformat(), "body": body}


def token_shares(series):
    shares = {}
    for row in series:
        if row["metric"] != "tokens":
            continue
        day = row["day"][:10]
        pairs = row["chef_values"]
        values = {key: D(str(value)) for key, value in pairs}
        if (day in shares or len(pairs) != 2 or set(values) != {"Open Weights","Closed Weights"}
                or not all(v.is_finite() and 0 <= v <= 100 for v in values.values())
                or abs(sum(values.values()) - 100) > D("0.01")):
            raise ValueError("Invalid weight series for " + day)
        shares[day] = values["Open Weights"]
    return shares


def compare(day, share, event):
    close = datetime.combine(day+timedelta(days=1), time(10), ET)
    ticker = "KXOPENSOURCESHARE-" + close.strftime("%y%b%d").upper()
    payload = event["body"]["event"]
    if payload["event_ticker"] != ticker or not payload["markets"]:
        raise ValueError("Missing event " + ticker)
    checks = []
    seen = set()
    for market in payload["markets"]:
        strike = D(str(market["floor_strike"]))
        contract = market["ticker"]
        strike_text = contract.rsplit("-T",1)[-1]
        date_phrase = f"{day:%b} {day.day}, {day.year}"
        if (market["event_ticker"] != ticker or contract in seen or not contract.startswith(ticker+"-T") or D(strike_text) != strike
                or datetime.fromisoformat(market["close_time"]) != close
                or f"for {date_phrase} is above {strike_text}%" not in market["rules_primary"]):
            raise ValueError("Contract identity or rules differ for " + contract)
        seen.add(contract)
        payout = market.get("settlement_value_dollars")
        result = market["result"]
        confirmed = (market["status"] == "finalized" and result in ("yes", "no")
                     and payout is not None and D(payout) == int(result == "yes")
                     and market.get("settlement_ts") and close <= datetime.fromisoformat(market["settlement_ts"])
                     <= datetime.fromisoformat(event["retrieved"]))
        expected = "yes" if share > strike else "no"
        checks.append({"ticker":contract, "strike":str(strike), "chart_implies":expected, "exchange_result":result,
                       "settlement_value_dollars":payout, "settled_at":market.get("settlement_ts"),
                       "status":market["status"], "check":("match" if expected == result else "disagreement") if confirmed else "unverified"})
    return {"observation_day":str(day),"event":ticker,"open_share_percent":str(share),"url":event["url"],
            "retrieved":event["retrieved"],"checks":checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start",type=date.fromisoformat)
    parser.add_argument("end",type=date.fromisoformat)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    if args.end < args.start or args.end >= datetime.now(ET).date():
        parser.error("Choose a completed observation window")
    days = [args.start+timedelta(days=i) for i in range((args.end-args.start).days+1)]
    urls = [f"{WEIGHTS}&from={args.start}&to={args.end}"] + [
        BASE+"/events/KXOPENSOURCESHARE-"+(day+timedelta(days=1)).strftime("%y%b%d").upper()+"?with_nested_markets=true" for day in days]
    with ThreadPoolExecutor(max_workers=3) as pool:
        chart,*events = pool.map(fetch,urls)
    shares = token_shares(chart["body"])
    families = [compare(day,shares[str(day)],event) for day,event in zip(days,events)]
    counts = {k:sum(c["check"] == k for family in families for c in family["checks"]) for k in ["match","disagreement","unverified"]}
    report = {"chart_url":chart["url"],"chart_retrieved":chart["retrieved"],"attribution":"Vercel AI Gateway, CC BY 4.0",
              "vintage":"Historical values retrieved after settlement. One underlying share observation per day.",
              "summary":counts,"families":families}
    with args.output.open("x",encoding="utf-8",newline="\n") as out:
        json.dump(report,out,indent=2)
        out.write("\n")
    print(counts, "across",len(days),"event families")


if __name__ == "__main__":
    main()
