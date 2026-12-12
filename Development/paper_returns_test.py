"""Known return checks for an active market, fractional final payout and an entry-specific fee."""
import unittest
from decimal import Decimal as D
from paper_returns import mark, one_fill_fee, quote

class PaperReturnsTest(unittest.TestCase):
    def setUp(self):
        self.rule={"ticker":"TEST","rules_primary":"synthetic","rules_secondary":"synthetic"}
        self.receipt={"url":"https://example.test/markets/TEST","retrieved":"2026-12-08T04:00:00Z",
                      "body":{"market":dict(self.rule,status="active",close_time="2026-12-11T15:00:00Z",
                                            yes_bid_dollars="0.19",yes_ask_dollars="0.20",yes_ask_size_fp="1.00")}}
        self.entry=quote(self.receipt,self.rule)
    def test_open(self):
        self.assertIsNone(mark(self.entry,self.receipt)["gross"])
    def test_depth(self):
        self.receipt["body"]["market"]["yes_ask_size_fp"]="0.99"
        self.assertEqual(quote(self.receipt,self.rule)["quantity"],0)
    def test_documented_rounding(self):
        self.assertEqual(one_fill_fee(D('0.055'),D(1),D('0.01')),D('0.005'))
        self.assertEqual(one_fill_fee(D('0.76'),D(1),D('0.0001')),D('0.0128'))
        self.assertEqual(one_fill_fee(D('0.76'),D(1),D('0.01')),D('0.02'))
    def test_fractional(self):
        self.receipt["retrieved"]="2026-12-12T20:00:00Z"
        self.receipt["body"]["market"].update(status="finalized",result="scalar",settlement_value_dollars="0.33",settlement_ts="2026-12-12T19:00:00Z")
        result=mark(self.entry,self.receipt)
        self.assertEqual(result["gross"],"0.13")
        self.assertIsNone(result["net"])
        fee={"ticker":"TEST","entry_retrieved":self.entry["retrieved"],"total_fee_dollars":"0.01",
             "source":"https://example.test/fee","calculation":"Synthetic one-cent fee"}
        self.assertEqual(mark(self.entry,self.receipt,fee)["net"],"0.12")
        self.assertRaises(ValueError,mark,self.entry,self.receipt,dict(fee,ticker="OTHER"))
        self.receipt["body"]["market"]["result"]="yes"
        self.assertRaises(ValueError,mark,self.entry,self.receipt)
if __name__=="__main__":
    unittest.main()
