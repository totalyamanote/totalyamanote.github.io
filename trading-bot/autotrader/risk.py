from __future__ import annotations
from dataclasses import dataclass


@dataclass
class RiskConfig:
    lot_size: int = 100              # Japanese stocks trade in 100-share units
    max_position_pct: float = 0.25   # max fraction of equity in one symbol
    stop_loss_pct: float = 0.08      # exit if close <= entry * (1 - x)
    max_daily_loss_pct: float = 0.03 # halt new buys for the day beyond this
    max_drawdown_pct: float = 0.20   # kill switch: flatten and stop trading


class RiskManager:
    def __init__(self, cfg: RiskConfig):
        self.cfg = cfg
        self.peak_equity = 0.0
        self.killed = False

    def update_equity(self, equity: float) -> None:
        self.peak_equity = max(self.peak_equity, equity)
        if self.peak_equity and equity <= self.peak_equity * (1 - self.cfg.max_drawdown_pct):
            self.killed = True

    def buy_qty(self, equity: float, cash: float, price: float, day_start_equity: float) -> int:
        if self.killed:
            return 0
        if day_start_equity and equity < day_start_equity * (1 - self.cfg.max_daily_loss_pct):
            return 0
        budget = min(cash, equity * self.cfg.max_position_pct)
        lots = int(budget // (price * self.cfg.lot_size))
        return lots * self.cfg.lot_size

    def stop_hit(self, entry: float, price: float) -> bool:
        return price <= entry * (1 - self.cfg.stop_loss_pct)
