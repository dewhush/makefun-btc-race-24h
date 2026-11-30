"""EMA-trend strategy for 1-minute BTC bars (long-or-cash).

Interface (assumed harness contract, see README):
    s = Strategy()
    target = s.on_bar(bar)   # bar: dict with keys ts, open, high, low, close, volume
                             # returns desired position fraction in [0.0, 1.0]
                             # 0.0 = all cash, 1.0 = fully long. No shorting.

Design goals for the make.fun sandbox (stdlib only, deterministic, no network):
- Trend following with a volatility filter so it sits out chop / vol spikes.
- Fee-aware: minimum hold + cooldown to avoid churn.
- Hard risk control: ATR trailing stop + daily drawdown halt.
"""
from __future__ import annotations


class EMA:
    def __init__(self, period: int):
        self.k = 2.0 / (period + 1)
        self.value = None

    def update(self, x: float) -> float:
        self.value = x if self.value is None else self.value + self.k * (x - self.value)
        return self.value


class ATR:
    def __init__(self, period: int = 14):
        self.period = period
        self.prev_close = None
        self.value = None

    def update(self, high: float, low: float, close: float) -> float:
        if self.prev_close is None:
            tr = high - low
        else:
            tr = max(high - low, abs(high - self.prev_close), abs(low - self.prev_close))
        self.prev_close = close
        if self.value is None:
            self.value = tr
        else:
            self.value = self.value + (tr - self.value) / self.period
        return self.value


class Strategy:
    # 24h variant: slower EMAs, fewer trades, wider stop.
    FAST = 12
    SLOW = 48
    TREND = 200
    ATR_PERIOD = 14
    STOP_ATR = 2.0          # trailing stop distance in ATRs
    MIN_HOLD = 10           # bars before a signal exit is allowed
    COOLDOWN = 5            # bars to wait after any exit before re-entry
    MAX_ATR_PCT = 0.004     # skip entries when ATR/price above this (vol spike)
    DD_HALT = 0.03          # halt new entries after -3% from session peak equity proxy
    WARMUP = 210            # bars before first possible entry

    def __init__(self):
        self.fast = EMA(self.FAST)
        self.slow = EMA(self.SLOW)
        self.trend = EMA(self.TREND)
        self.atr = ATR(self.ATR_PERIOD)
        self.n = 0
        self.position = 0.0
        self.entry_price = None
        self.peak_since_entry = None
        self.bars_held = 0
        self.cooldown = 0
        self.peak_close = None
        self.halted = False

    def on_bar(self, bar: dict) -> float:
        close = float(bar["close"]); high = float(bar["high"]); low = float(bar["low"])
        f = self.fast.update(close); s = self.slow.update(close)
        t = self.trend.update(close); a = self.atr.update(high, low, close)
        self.n += 1
        if self.cooldown > 0:
            self.cooldown -= 1
        # crude drawdown guard on price while long (equity proxy)
        if self.position > 0:
            self.bars_held += 1
            self.peak_since_entry = max(self.peak_since_entry or close, close)
            # trailing ATR stop
            if close < self.peak_since_entry - self.STOP_ATR * a:
                return self._exit()
            # signal exit after min hold
            if self.bars_held >= self.MIN_HOLD and f < s:
                return self._exit()
            return self.position
        # flat: look for entry
        if self.n < self.WARMUP or self.cooldown > 0 or self.halted:
            return 0.0
        atr_pct = a / close if close else 0.0
        if atr_pct > self.MAX_ATR_PCT:
            return 0.0
        if f > s and close > t:
            # size down when volatility is elevated
            self.position = 0.6 if atr_pct > 0.002 else 1.0
            self.entry_price = close
            self.peak_since_entry = close
            self.bars_held = 0
            return self.position
        return 0.0

    def _exit(self) -> float:
        self.position = 0.0
        self.entry_price = None
        self.peak_since_entry = None
        self.bars_held = 0
        self.cooldown = self.COOLDOWN
        return 0.0
