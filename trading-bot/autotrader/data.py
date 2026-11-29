from __future__ import annotations
import csv
import math
import random
from .models import Bar


def load_csv(path: str) -> list[Bar]:
    """CSV columns: date,open,high,low,close[,volume] (header required)."""
    bars = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            r = {k.strip().lower(): v for k, v in r.items()}
            bars.append(Bar(r["date"], float(r["open"]), float(r["high"]),
                            float(r["low"]), float(r["close"]),
                            float(r.get("volume") or 0)))
    return sorted(bars, key=lambda b: b.date)


def synthetic(n: int = 750, seed: int = 1, start: float = 3000.0) -> list[Bar]:
    """Geometric random walk with slow regime drift, for offline demos/tests."""
    rng = random.Random(seed)
    price, bars = start, []
    for i in range(n):
        drift = 0.0006 * math.sin(i / 90)
        o = price
        c = o * (1 + drift + rng.gauss(0, 0.014))
        hi = max(o, c) * (1 + abs(rng.gauss(0, 0.004)))
        lo = min(o, c) * (1 - abs(rng.gauss(0, 0.004)))
        bars.append(Bar(f"D{i:04d}", o, hi, lo, c, 100000))
        price = c
    return bars
