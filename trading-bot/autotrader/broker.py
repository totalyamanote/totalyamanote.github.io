from __future__ import annotations
from typing import Protocol
from .models import Fill, Order, Side


class Broker(Protocol):
    cash: float
    positions: dict[str, int]
    def execute(self, order: Order, price: float, date: str) -> Fill | None: ...


class PaperBroker:
    """Simulated broker: fills at given price +/- slippage, charges commission."""

    def __init__(self, cash: float, fee_rate: float = 0.0005, slippage: float = 0.0005):
        self.cash = cash
        self.fee_rate, self.slippage = fee_rate, slippage
        self.positions: dict[str, int] = {}
        self.avg_price: dict[str, float] = {}

    def execute(self, order: Order, price: float, date: str) -> Fill | None:
        if order.qty <= 0:
            return None
        if order.side is Side.BUY:
            px = price * (1 + self.slippage)
            cost = px * order.qty
            fee = cost * self.fee_rate
            if cost + fee > self.cash:
                return None
            self.cash -= cost + fee
            self.positions[order.symbol] = self.positions.get(order.symbol, 0) + order.qty
            self.avg_price[order.symbol] = px
        else:
            held = self.positions.get(order.symbol, 0)
            qty = min(order.qty, held)
            if qty <= 0:
                return None
            px = price * (1 - self.slippage)
            proceeds = px * qty
            fee = proceeds * self.fee_rate
            self.cash += proceeds - fee
            self.positions[order.symbol] = held - qty
            if self.positions[order.symbol] == 0:
                self.avg_price.pop(order.symbol, None)
            order = Order(order.symbol, order.side, qty, order.reason)
        return Fill(date, order.symbol, order.side, order.qty, px, fee, order.reason)

    def equity(self, prices: dict[str, float]) -> float:
        return self.cash + sum(q * prices[s] for s, q in self.positions.items())


class LiveBroker:
    """Placeholder for a real broker (kabu STATION / Rakuten / SBI / Alpaca ...).

    Intentionally unimplemented: real-money execution needs your own broker API
    credentials, compliance review and extensive paper-trading first.
    """

    def __init__(self, *_, **__):
        raise NotImplementedError(
            "Live trading is not implemented. Implement Broker.execute() against "
            "your broker's API and validate with PaperBroker first.")
