"""Backtest runner (also the sandbox entry point shape).

ASSUMED harness contract (unverified — see README): the sandbox imports
strategy.Strategy and calls on_bar(bar) per 1-minute bar, applying the
returned target position at the NEXT bar's open (one-bar latency).
This main.py reproduces that locally: generate synthetic bars, run the
strategy, print PnL. Deterministic: same seed -> identical output.
"""
from __future__ import annotations
import random, sys
from strategy import Strategy

START_CASH = 1000.0
FEE_BPS = 5.0  # per side, assumed; sensitivity printed at 2/5/10 bps


def gen_bars(seed: int, n: int = 4320):
    """Regime-switching random walk: trend / chop / vol-spike regimes."""
    rng = random.Random(seed)
    price = 95000.0
    bars, regime, left = [], "chop", 0
    for i in range(n):
        if left <= 0:
            regime = rng.choices(["up", "down", "chop", "spike"], [0.3, 0.25, 0.35, 0.1])[0]
            left = rng.randint(120, 600)
        left -= 1
        drift = {"up": 0.00025, "down": -0.00025, "chop": 0.0, "spike": 0.0}[regime]
        vol = {"up": 0.0006, "down": 0.0006, "chop": 0.0004, "spike": 0.0025}[regime]
        o = price
        c = price * (1 + drift + rng.gauss(0, vol))
        h = max(o, c) * (1 + abs(rng.gauss(0, vol / 2)))
        l = min(o, c) * (1 - abs(rng.gauss(0, vol / 2)))
        bars.append({"ts": i, "open": o, "high": h, "low": l, "close": c, "volume": 1.0})
        price = c
    return bars


def backtest(bars, fee_bps=FEE_BPS):
    strat = Strategy()
    cash, units, trades = START_CASH, 0.0, 0
    pending = None  # (target_fraction) to fill at next bar open
    fee = fee_bps / 10000.0
    for bar in bars:
        if pending is not None:
            equity = cash + units * bar["open"]
            want_units = equity * pending / bar["open"]
            delta = want_units - units
            if abs(delta) > 1e-9:
                cost = abs(delta) * bar["open"] * fee
                cash -= delta * bar["open"] + cost
                units = want_units
                trades += 1
            pending = None
        target = strat.on_bar(bar)
        cur_frac = (units * bar["close"]) / (cash + units * bar["close"]) if (cash + units * bar["close"]) else 0.0
        if abs(target - cur_frac) > 0.01:
            pending = target
    final = cash + units * bars[-1]["close"]
    return final, trades


def main():
    seeds = [int(x) for x in sys.argv[1:]] or [1, 2, 3, 4, 5]
    for fee in (2.0, 5.0, 10.0):
        results = []
        for seed in seeds:
            bars = gen_bars(seed)
            final, trades = backtest(bars, fee)
            buyhold = START_CASH * bars[-1]["close"] / bars[0]["open"]
            results.append((seed, final, trades, buyhold))
        avg = sum(r[1] for r in results) / len(results)
        print(f"fee {fee:.0f}bps/side:")
        for seed, final, trades, bh in results:
            print(f"  seed {seed}: final ${final:,.2f} ({(final/START_CASH-1)*100:+.2f}%) trades={trades} buy&hold ${bh:,.2f}")
        print(f"  avg final ${avg:,.2f} ({(avg/START_CASH-1)*100:+.2f}%)")


if __name__ == "__main__":
    main()
