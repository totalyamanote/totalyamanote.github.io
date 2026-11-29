from __future__ import annotations
from dataclasses import dataclass, field
from .broker import PaperBroker
from .models import Bar, Fill, Order, Side
from .risk import RiskConfig, RiskManager
from .strategy import Strategy


@dataclass
class Result:
    fills: list[Fill] = field(default_factory=list)
    equity_curve: list[float] = field(default_factory=list)
    killed: bool = False

    def stats(self) -> dict[str, float]:
        eq = self.equity_curve
        peak, mdd = eq[0], 0.0
        for e in eq:
            peak = max(peak, e)
            mdd = max(mdd, (peak - e) / peak)
        rets = [b / a - 1 for a, b in zip(eq, eq[1:])]
        mean = sum(rets) / len(rets) if rets else 0.0
        var = sum((r - mean) ** 2 for r in rets) / len(rets) if rets else 0.0
        sharpe = (mean / var ** 0.5) * 252 ** 0.5 if var > 0 else 0.0
        return {"total_return_pct": (eq[-1] / eq[0] - 1) * 100,
                "max_drawdown_pct": mdd * 100, "sharpe": sharpe,
                "trades": float(len(self.fills)), "final_equity": eq[-1]}


def run(symbol: str, bars: list[Bar], strategy: Strategy, broker: PaperBroker,
        risk_cfg: RiskConfig | None = None) -> Result:
    """Signal is computed at close of bar t, executed at open of bar t+1 (no look-ahead)."""
    risk = RiskManager(risk_cfg or RiskConfig())
    res = Result()
    pending: bool | None = None
    day_start_equity = broker.cash
    for i, bar in enumerate(bars):
        # 1) execute yesterday's decision at today's open
        held = broker.positions.get(symbol, 0)
        if pending is not None:
            day_start_equity = broker.equity({symbol: bar.open})
            if pending and held == 0:
                q = risk.buy_qty(day_start_equity, broker.cash, bar.open, day_start_equity)
                f = broker.execute(Order(symbol, Side.BUY, q, "signal"), bar.open, bar.date)
                if f: res.fills.append(f)
            elif not pending and held > 0:
                f = broker.execute(Order(symbol, Side.SELL, held, "signal/flatten"), bar.open, bar.date)
                if f: res.fills.append(f)
        # 2) intraday stop-loss
        held = broker.positions.get(symbol, 0)
        if held > 0:
            entry = broker.avg_price[symbol]
            stop = entry * (1 - risk.cfg.stop_loss_pct)
            if bar.low <= stop:
                px = min(bar.open, stop)  # gap-down fills at open
                f = broker.execute(Order(symbol, Side.SELL, held, "stop-loss"), px, bar.date)
                if f: res.fills.append(f)
        # 3) end of day: mark to market, kill switch, new signal
        equity = broker.equity({symbol: bar.close})
        res.equity_curve.append(equity)
        risk.update_equity(equity)
        if risk.killed:
            held = broker.positions.get(symbol, 0)
            if held:
                f = broker.execute(Order(symbol, Side.SELL, held, "kill-switch"), bar.close, bar.date)
                if f: res.fills.append(f)
            res.killed = True
            res.equity_curve[-1] = broker.equity({symbol: bar.close})
            res.equity_curve += [res.equity_curve[-1]] * (len(bars) - i - 1)
            break
        pending = strategy.target_position(bars[: i + 1])
    return res
