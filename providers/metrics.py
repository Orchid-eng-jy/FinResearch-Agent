"""USD millions and million shares. Returns are decimal fractions."""

import math

import numpy as np
import pandas as pd


def ratio(a: float | None, b: float | None) -> float | None:
    if a is None or b is None or b <= 0 or not all(map(math.isfinite, (a, b))):
        return None
    v = a / b
    return v if math.isfinite(v) else None


def fundamentals(f: dict, price: float | None) -> dict:
    shares = f.get("shares")
    cap = price * shares if price and price > 0 and shares and shares > 0 else None
    eq, op = f.get("equity"), f.get("opening")
    avg = (eq + op) / 2 if eq and op and min(eq, op) > 0 else None
    g = ratio(f.get("revenue"), f.get("prior"))
    return dict(
        pe=ratio(cap, f.get("profit")),
        pb=ratio(cap, eq),
        roe=ratio(f.get("profit"), avg),
        growth=g - 1 if g is not None else None,
    )


def performance(prices: list) -> dict:
    s = pd.Series(prices, dtype="float64")
    if len(s) < 2 or not np.isfinite(s).all() or (s <= 0).any():
        return dict(total=None, vol=None, drawdown=None)
    return dict(
        total=float(s.iloc[-1] / s.iloc[0] - 1),
        vol=float(s.pct_change().std(ddof=1) * np.sqrt(252)) if len(s) > 2 else None,
        drawdown=float((s / s.cummax() - 1).min()),
    )
