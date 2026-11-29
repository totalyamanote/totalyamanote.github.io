from __future__ import annotations
from typing import Protocol
from .models import Bar


class Strategy(Protocol):
    def target_position(self, history: list[Bar]) -> bool:
        """True = want to be long, False = want to be flat."""


class SmaCross:
    """Long when fast SMA > slow SMA, else flat. Uses only data up to `history[-1]`."""

    def __init__(self, fast: int = 20, slow: int = 60):
        if fast >= slow:
            raise ValueError("fast must be < slow")
        self.fast, self.slow = fast, slow

    @staticmethod
    def _sma(bars: list[Bar], n: int) -> float:
        return sum(b.close for b in bars[-n:]) / n

    def target_position(self, history: list[Bar]) -> bool:
        if len(history) < self.slow:
            return False
        return self._sma(history, self.fast) > self._sma(history, self.slow)
