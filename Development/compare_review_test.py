"""Exercise the same comparison path used by the Saturday review with synthetic closes."""
import copy
import json
import unittest
from datetime import timedelta
from unittest.mock import patch

from compare_review import ROOT, compare, instant, market_cell

report = json.loads((ROOT/"Deliverables/evaluation-run.json").read_text())
book = ROOT/"Deliverables/Week-1-review.xlsx"
ticker = "KXOPENSOURCESHARE-26DEC11-T55.4"
cutoff = instant(report["questions"][0]["cutoff"])
frozen = cutoff - timedelta(days=1)


def archive(contract, bars):
    return dict(body=dict(ticker=contract,candlesticks=bars),url="https://example.test",retrieved=cutoff.isoformat())


def bar(offset, bid, ask):
    return dict(end_period_ts=int(cutoff.timestamp())+offset,yes_bid=dict(close_dollars=bid),yes_ask=dict(close_dollars=ask))


class ComparisonTest(unittest.TestCase):
    def test_provider_benchmark_availability(self):
        from provider_benchmark import verified_benchmarks
        frozen = verified_benchmarks()
        recorded = instant(frozen["asOf"])
        def get(path):
            return archive(path.split("/markets/")[1].split("/")[0],[])
        for at,expected in [(recorded-timedelta(microseconds=1),None),(recorded,26/28)]:
            sample=dict(report,evaluatedAt=at.isoformat())
            scored=compare(sample,book,get)
            row=next(r for r in scored["questions"] if r["questionId"]=="P05")
            self.assertEqual(row["cells"]["Historical"]["probability"],expected)
            self.assertIsNone(row["cells"]["Historical"]["brier"])

    def test_time_selection(self):
        bars = [bar(0,"0.20","0.40"),bar(60,"0.80","0.90")]
        result = market_cell(ticker,cutoff,frozen,lambda _:archive(ticker,bars))
        self.assertAlmostEqual(result["probability"],0.30)
        self.assertEqual(result["ageSeconds"],0)
        for excluded in [[bar(-3600,".2",".4")],[bar(0,".8",".4")],[bar(0,None,".4")],[]]:
            self.assertIsNone(market_cell(ticker,cutoff,frozen,lambda _:archive(ticker,excluded))["probability"])
        with self.assertRaises(ValueError):
            market_cell(ticker,cutoff,frozen,lambda _:archive("OTHER",bars))

    def test_paired_support_and_personal_cutoff(self):
        sample = copy.deepcopy(report)
        sample["evaluatedAt"]="2026-12-14T00:00:00Z"
        for row in sample["questions"]:
            row.update(status="verified", outcome=1)
        def get(path):
            contract = path.split("/markets/")[1].split("/")[0]
            return archive(contract,[bar(0,".2",".4")] if contract != ticker else [])
        from collections import defaultdict
        log = defaultdict(list)
        log["P04"] = [(cutoff,dict(probability=.8)),(cutoff+timedelta(milliseconds=1),dict(probability=0))]
        with patch("compare_review.personal_entries",return_value=log):
            scored = compare(sample,book,get)
        pairs = {(r["analyst"],r["comparator"]):r for r in scored["pairedFamilyScores"]}
        self.assertEqual(pairs["Combined","Market"]["families"],[sample["questions"][3]["family"]])
        self.assertEqual(pairs["Combined","Historical"]["families"],["open-weight-share","P05","P06"])
        self.assertAlmostEqual(pairs["Combined","Carlos"]["comparatorBrier"],.04)


if __name__ == "__main__":
    unittest.main()
