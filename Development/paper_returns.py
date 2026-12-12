"""Freeze a one-contract YES paper scenario, then mark it against official payouts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import json
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "https://external-api.kalshi.com/trade-api/v2"
RULES = Path(__file__).resolve().parents[1]/"References/kalshi-settlement-rules.json"
D = Decimal
FEE_SCHEDULE = 'https://web.archive.org/web/20260214014036id_/https://kalshi.com/docs/kalshi-fee-schedule.pdf'
FEE_ROUNDING = 'https://docs.kalshi.com/getting_started/fee_rounding.md'


def fetch(path):
    url = BASE + path
    with urlopen(Request(url,headers={"User-Agent":"PredictiveMarkets-Research/1.0"}),timeout=25) as response:
        body = json.load(response)
    return {"url":url,"retrieved":datetime.now(timezone.utc).isoformat(),"body":body}


def quote(receipt, rule):
    market = receipt["body"]["market"]
    if market["ticker"] != rule["ticker"] or market["rules_primary"] != rule["rules_primary"] or market["rules_secondary"] != rule["rules_secondary"]:
        raise ValueError("Contract or settlement rule changed")
    time = datetime.fromisoformat(receipt["retrieved"])
    ask = D(market["yes_ask_dollars"])
    bid = D(market["yes_bid_dollars"])
    size = D(market["yes_ask_size_fp"])
    eligible = (market["status"] == "active" and time < datetime.fromisoformat(market["close_time"])
                and 0 <= bid <= ask < 1 and ask > 0 and size >= 1)
    return {"ticker":market["ticker"],"source":receipt["url"],"retrieved":receipt["retrieved"],
            "close_time":market["close_time"],"market_status":market["status"],"bid":str(bid),"ask":str(ask),
            "displayed_yes_ask_size":str(size),"quantity":int(eligible),"hypothetical_entry_cost":str(ask) if eligible else None}


def capture():
    rules = json.loads(RULES.read_text(encoding="utf-8-sig"))
    events = sorted({r["ticker"].rsplit("-",1)[0] for r in rules})
    series = sorted({e.split("-")[0] for e in events})
    paths = ["/markets/"+r["ticker"] for r in rules]
    fee_paths = ["/series/"+s for s in series]+["/events/fee_changes?event_ticker="+e for e in events]
    with ThreadPoolExecutor(max_workers=3) as pool:
        receipts = list(pool.map(fetch,paths+fee_paths))
    return {"policy":"One hypothetical YES contract per listed Week 1 market at the displayed ask if at least one contract is offered before close. Hold to official settlement. Quote-only scenario.",
            "entries":[quote(r,rule) for r,rule in zip(receipts[:len(paths)],rules,strict=True)],
            "fee_sources":receipts[len(paths):]}


def mark(entry,receipt,fee=None):
    market = receipt["body"]["market"]
    if market["ticker"] != entry["ticker"] or receipt["url"] != entry["source"]:
        raise ValueError("Settlement belongs to another contract")
    result = dict(ticker=market["ticker"],quantity=entry["quantity"],retrieved=receipt["retrieved"],source=receipt["url"],
                  state="awaiting settlement",payout=None,gross=None,fee=None,net=None)
    if not entry["quantity"]:
        return dict(result,state="no qualifying quote")
    if market["status"] != "finalized":
        return result
    payout = market.get("settlement_value_dollars")
    settled = market.get("settlement_ts")
    if payout is None or not settled or not (datetime.fromisoformat(entry["retrieved"]) < datetime.fromisoformat(settled)
                                              <= datetime.fromisoformat(receipt["retrieved"])):
        return dict(result,state="incomplete settlement evidence")
    if market["result"] not in ("yes","no","scalar"):
        return dict(result,state="settlement result requires review")
    payout = D(payout)
    if not 0 <= payout <= 1 or (market["result"] in ("yes","no") and payout != int(market["result"]=="yes")):
        raise ValueError("Inconsistent exchange payout")
    gross = payout-D(entry["hypothetical_entry_cost"])
    result.update(state="fee unverified", payout=str(payout), gross=str(gross),settled_at=settled)
    if fee is not None:
        if (fee["ticker"] != entry["ticker"] or fee["entry_retrieved"] != entry["retrieved"]
                or not fee["source"].startswith("https://") or not fee["calculation"].strip()):
            raise ValueError("Fee record must identify this entry, its source and its calculation")
        charge = D(fee["total_fee_dollars"])
        if not charge.is_finite() or charge < 0: raise ValueError("Invalid fee")
        result.update(state="settled",fee=str(charge),net=str(gross-charge),fee_record=fee)
    return result


def one_fill_fee(price, multiplier, balance_precision):
    trade_fee = (D('0.07') * multiplier * price * (1-price)).quantize(D('0.000001'), rounding=ROUND_CEILING)
    aligned_change = (-price-trade_fee).quantize(balance_precision, rounding=ROUND_FLOOR)
    return -aligned_change-price


def fee_scenarios(ledger, fetcher=fetch):
    """Calculate two single-fill fee scenarios for the frozen general-fee contracts."""
    opening = {r['url']:r['body'] for r in ledger['fee_sources']}
    series = sorted({r['ticker'].split('-',1)[0] for r in ledger['entries']})
    events = sorted({r['ticker'].rsplit('-',1)[0] for r in ledger['entries']})
    series_paths = {s:f'/series/{s}' for s in series}
    event_paths = {e:f'/events/fee_changes?event_ticker={e}' for e in events}
    history_paths = {s:f'/series/fee_changes?series_ticker={s}&show_historical=true' for s in series}
    paths = [*series_paths.values(),*event_paths.values(),*history_paths.values()]
    with ThreadPoolExecutor(max_workers=3) as pool:
        current = dict(zip(paths,pool.map(fetcher,paths),strict=True))
    for path in paths:
        if current[path]['url'] != BASE+path:
            raise ValueError('Wrong fee source receipt')
    for name, path in series_paths.items():
        before = opening[BASE+path]['series']
        after = current[path]['body']['series']
        if any(r['ticker'] != name or r['fee_type'] != 'quadratic' or D(str(r['fee_multiplier'])) != 1 for r in (before,after)):
            raise ValueError('Series fee model requires review: '+name)
        if current[history_paths[name]]['body']['series_fee_change_arr'] != []:
            raise ValueError('Series fee history requires review: '+name)
    for name, path in event_paths.items():
        for body in (opening[BASE+path],current[path]['body']):
            if body['event_fee_changes'] != [] or body['cursor'] != '':
                raise ValueError('Event fee override or additional page requires review: '+name)
    rows = []
    for entry in ledger['entries']:
        if not entry['quantity']:
            continue
        price = D(entry['ask'])
        if entry['quantity'] != 1 or not 0 < price < 1 or price != D(entry['hypothetical_entry_cost']):
            raise ValueError('Unexpected fee scenario entry')
        rows.append(dict(ticker=entry['ticker'],entry_retrieved=entry['retrieved'],ask=str(price),
                         direct_grid_fee=str(one_fill_fee(price,D(1),D('0.0001'))),
                         cent_grid_fee=str(one_fill_fee(price,D(1),D('0.01')))))
    totals = {k:str(sum(D(row[k]) for row in rows)) for k in ('direct_grid_fee','cent_grid_fee')}
    return dict(state='paper fee scenarios',
                assumption='One hypothetical immediately matched fill per contract. Archived general quadratic coefficient, current documented balance grids. No account membership assumed or execution claimed.',
                sources={'archived_fee_schedule':FEE_SCHEDULE,'rounding_reference':FEE_ROUNDING},
                entries=rows,totals=totals,exchange_receipts=list(current.values()))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    c=sub.add_parser("capture")
    c.add_argument("output",type=Path)
    m=sub.add_parser("mark")
    m.add_argument("entries",type=Path)
    m.add_argument("output",type=Path)
    m.add_argument("--verified-fees",type=Path,help="JSON list of independently verified per-entry fee records")
    f=sub.add_parser('fee-scenarios')
    f.add_argument('entries',type=Path)
    f.add_argument('output',type=Path)
    args=p.parse_args()
    if args.command == "capture":
        report=capture()
    elif args.command == 'fee-scenarios':
        report=fee_scenarios(json.loads(args.entries.read_text(encoding='utf-8-sig')))
    else:
        entries=json.loads(args.entries.read_text())["entries"]
        fees=json.loads(args.verified_fees.read_text()) if args.verified_fees else []
        by_ticker={f["ticker"]:f for f in fees}
        if len(by_ticker)!=len(fees) or set(by_ticker)-{e["ticker"] for e in entries}: raise ValueError("Unexpected or duplicate fee record")
        with ThreadPoolExecutor(max_workers=3) as pool:
            receipts=pool.map(fetch,["/markets/"+e["ticker"] for e in entries])
            report={"entries":[mark(e,r,by_ticker.get(e["ticker"])) for e,r in zip(entries,receipts,strict=True)]}
    with args.output.open("x",encoding="utf-8",newline="\n") as out:
        json.dump(report,out,indent=2)
        out.write("\n")
    if args.command == 'fee-scenarios':
        print(report['totals'])
    else:
        print([(r["ticker"],r.get("state","quoted"),r["quantity"]) for r in report["entries"]])


if __name__ == "__main__":
    main()
