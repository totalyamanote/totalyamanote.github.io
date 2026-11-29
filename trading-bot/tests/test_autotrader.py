import unittest
from autotrader.broker import PaperBroker, LiveBroker
from autotrader.data import synthetic
from autotrader.engine import run
from autotrader.models import Bar, Order, Side
from autotrader.risk import RiskConfig, RiskManager
from autotrader.strategy import SmaCross


class AlwaysLong:
    def target_position(self, history): return True


class T(unittest.TestCase):
    def test_lot_size_and_position_cap(self):
        r = RiskManager(RiskConfig())
        q = r.buy_qty(1_000_000, 1_000_000, 3000, 1_000_000)
        self.assertEqual(q % 100, 0)
        self.assertLessEqual(q * 3000, 250_000)

    def test_daily_loss_and_kill(self):
        r = RiskManager(RiskConfig())
        self.assertEqual(r.buy_qty(950_000, 950_000, 100, 1_000_000), 0)
        r.update_equity(1_000_000); r.update_equity(790_000)
        self.assertTrue(r.killed)
        self.assertEqual(r.buy_qty(790_000, 790_000, 100, 790_000), 0)

    def test_broker_rejects_overspend_and_oversell(self):
        b = PaperBroker(10_000)
        self.assertIsNone(b.execute(Order("X", Side.BUY, 100, ""), 1000, "d"))
        self.assertIsNone(b.execute(Order("X", Side.SELL, 100, ""), 1000, "d"))

    def test_stop_loss_triggers(self):
        bars = [Bar(f"D{i}", 100, 101, 99, 100) for i in range(5)]
        bars += [Bar("D5", 100, 100, 80, 85)] + [Bar(f"E{i}", 85, 86, 84, 85) for i in range(3)]
        res = run("X", bars, AlwaysLong(), PaperBroker(1_000_000), RiskConfig(max_position_pct=0.9))
        self.assertTrue(any(f.reason == "stop-loss" for f in res.fills))

    def test_no_lookahead_fill_price_is_next_open(self):
        bars = [Bar(f"D{i}", 100 + i, 101 + i, 99 + i, 100 + i) for i in range(5)]
        res = run("X", bars, AlwaysLong(), PaperBroker(1_000_000, slippage=0, fee_rate=0))
        self.assertEqual(res.fills[0].date, "D1")
        self.assertEqual(res.fills[0].price, bars[1].open)

    def test_backtest_runs_and_is_deterministic(self):
        a = run("X", synthetic(), SmaCross(), PaperBroker(3_000_000)).stats()
        b = run("X", synthetic(), SmaCross(), PaperBroker(3_000_000)).stats()
        self.assertEqual(a, b)
        self.assertGreater(a["final_equity"], 0)

    def test_live_broker_disabled(self):
        with self.assertRaises(NotImplementedError):
            LiveBroker()


if __name__ == "__main__":
    unittest.main()
