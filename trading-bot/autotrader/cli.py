from __future__ import annotations
import argparse
from .broker import PaperBroker
from .data import load_csv, synthetic
from .engine import run
from .risk import RiskConfig
from .strategy import SmaCross


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="autotrader", description="Backtest / paper-trade a stock strategy")
    p.add_argument("--csv", help="OHLCV CSV (date,open,high,low,close,volume); default: synthetic data")
    p.add_argument("--symbol", default="7203")
    p.add_argument("--cash", type=float, default=3_000_000)
    p.add_argument("--fast", type=int, default=20)
    p.add_argument("--slow", type=int, default=60)
    p.add_argument("--stop-loss", type=float, default=0.08)
    p.add_argument("--max-position", type=float, default=0.25)
    a = p.parse_args(argv)

    bars = load_csv(a.csv) if a.csv else synthetic()
    res = run(a.symbol, bars, SmaCross(a.fast, a.slow), PaperBroker(a.cash),
              RiskConfig(stop_loss_pct=a.stop_loss, max_position_pct=a.max_position))
    s = res.stats()
    bh = (bars[-1].close / bars[0].close - 1) * 100
    print(f"{'DATA':<18}{a.csv or 'synthetic'} ({len(bars)} bars)")
    print(f"{'Total return':<18}{s['total_return_pct']:+.2f}%   (buy&hold {bh:+.2f}%)")
    print(f"{'Max drawdown':<18}{s['max_drawdown_pct']:.2f}%")
    print(f"{'Sharpe (ann.)':<18}{s['sharpe']:.2f}")
    print(f"{'Fills':<18}{int(s['trades'])}   kill-switch: {res.killed}")
    print(f"{'Final equity':<18}¥{s['final_equity']:,.0f}")
    print("\n※ 過去データのシミュレーション結果であり、将来の利益を保証しません。")


if __name__ == "__main__":
    main()
