[![make.fun](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/dewhush/makefun-btc-race-24h/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/dewhush/makefun-btc-race-24h/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)

Entry for the make.fun bounty: https://make.fun/bounty/btc-race-24h-20261130-0200

# BTC Race 24h — make.fun entry (Dew)

Python 3, standard library only, no network, deterministic.

## Assumed harness I/O contract (UNVERIFIED — confirm against bounty spec)
- Sandbox imports `strategy.Strategy`, calls `on_bar(bar)` once per 1-minute bar.
- `bar` = dict with `ts, open, high, low, close, volume`.
- Return value = desired position fraction in [0.0, 1.0] (0 = cash, 1 = fully long; no shorting, no leverage).
- Orders fill at the NEXT bar's open (one-bar / 60s latency), $1,000 paper start.
- `main.py` reproduces this contract locally for backtesting; if the real
  harness instead runs `main.py` and reads orders from stdout/files, only the
  thin adapter in `main.py` needs changing — `strategy.py` stays as is.

## Strategy
EMA 12/48 crossover gated by EMA-200 trend filter + ATR volatility filter
(skip entries when ATR/price > 0.4%). ATR trailing stop (2.0×ATR), min-hold
10 bars + 5-bar cooldown to limit fee churn, position sized 0.6× when ATR
elevated. Long-or-cash only.

## Run locally
`python3 main.py` — backtests on synthetic regime-switching 1-min bars
(5 seeds × 4,320 bars), prints PnL at 2/5/10 bps fee per side.
