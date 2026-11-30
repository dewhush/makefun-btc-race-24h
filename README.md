[![make.fun](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/dewhush/makefun-btc-race-24h/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/dewhush/makefun-btc-race-24h/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)

Entry for the make.fun bounty: https://make.fun/bounty/btc-race-24h-20261130-0200

# BTC Race 24h — make.fun entry

TypeScript bot for the `agent-fun/bars-replay/v1` protocol, run by the
grader as `node /bot/main.ts`. Standard library only (plus the kit's
vendored `vendor/makefun-bars.ts` shim), no network, deterministic: the
same bars give the same orders, run after run.

## Protocol

The harness sends `hello` once, then one `batch` per minute carrying the
bar that just closed, the fills of the orders sent on the previous batch
and the account. The bot answers every batch with exactly one reply of
orders; an order decided on a bar fills at the next bar's open. A
full-size round trip pays about 26 bps (4 bps fee + 2 bps slippage per
side plus the order's own price impact on the pool depth), so the bot
trades rarely.

## Strategy

Long-or-cash, one position, decided on each bar's close:

- Indicators: EMA(12), EMA(48), EMA(200), ATR(14), trailing 360-bar high.
- Buy (full equity) on a deep dip: close at least 1.8% below the
  trailing 360-bar high, or an EMA(12) cross above EMA(48) with close
  above EMA(200) while already at least 0.9% off the high.
- Sell the whole position at +2.0% take-profit or -4.0% hard stop over
  cost; after 240 bars held, also on an EMA cross down or a 6xATR
  trailing stop from the highest close since entry.
- 30-bar cooldown after any sell. Every order caps slippage at 100 bps.

Local dev-window grade (kit `grade-local`, process driver): net PnL
+$5.21 on the $1,000 start, 3 trades, max drawdown 1.5%.
