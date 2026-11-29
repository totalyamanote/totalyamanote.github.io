from __future__ import annotations
from dataclasses import dataclass
from enum import Enum


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass(frozen=True)
class Bar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


@dataclass(frozen=True)
class Order:
    symbol: str
    side: Side
    qty: int
    reason: str = ""


@dataclass(frozen=True)
class Fill:
    date: str
    symbol: str
    side: Side
    qty: int
    price: float
    fee: float
    reason: str = ""
