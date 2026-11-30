// EMA-trend + dip-entry bot for agent-fun/bars-replay/v1 (make.fun BTC 24h race).
//
// The harness sends hello once, then one batch per minute: the bar that
// just closed, the fills of the orders sent on the previous batch and the
// account. We answer every batch with exactly one reply of orders; an
// order decided on a bar fills at the next bar's open. A full-size round
// trip pays about 26 bps (4 bps fee + 2 bps slippage per side plus the
// order's own price impact on the pool depth), so the bot trades rarely:
// it only buys a real dip under a rising long trend, and only sells on a
// take-profit, a trend break or a hard stop.
//
// Rules (per bar close, long or cash, one position):
// - Track EMA(12), EMA(48) and EMA(200) of closes, ATR(14), and the
//   trailing 360-bar high.
// - Buy when flat, past warmup, close is at least DIP_BPS below the
//   trailing high (a real dip, not noise) and close is above EMA(200)
//   (the long trend is still up), or EMA(12) crosses above EMA(48) with
//   close above EMA(200). Size: SIZE_FRAC of equity.
// - Sell the whole position when any of: value >= cost * (1 + TP_BPS),
//   value <= cost * (1 - SL_BPS), EMA(12) < EMA(48) after MIN_HOLD bars,
//   or close falls STOP_ATR ATRs below the highest close since entry.
// - Cooldown COOLDOWN bars after any sell before the next buy.
//
// Deterministic: floats on + - * / only, no clock, no randomness.

import { runBars, type Bar, type BarsState, type BuyInput, type SellInput } from './vendor/makefun-bars.ts';

const SYMBOL = 'CBBTC';
const FAST = 12;
const SLOW = 48;
const TREND = 200;
const ATR_PERIOD = 14;
const HIGH_WINDOW = 360;
const DIP_BPS = 180; // buy a dip at least 1.8% under the trailing high
const TP_BPS = 200; // take profit at +2.0% over cost
const SL_BPS = 400; // hard stop at -4.0% under cost
const STOP_ATR = 6;
const MIN_HOLD = 240;
const COOLDOWN = 30;
const SIZE_FRAC = 1.0;
const MAX_SLIPPAGE_BPS = 100;

interface Ema { span: number; warm: number[]; value: number | null }
function newEma(span: number): Ema { return { span, warm: [], value: null }; }
function stepEma(e: Ema, x: number): void {
  if (e.value !== null) { e.value += (2 / (e.span + 1)) * (x - e.value); return; }
  e.warm.push(x);
  if (e.warm.length === e.span) e.value = e.warm.reduce((a, b) => a + b, 0) / e.span;
}

const fast = newEma(FAST);
const slow = newEma(SLOW);
const trend = newEma(TREND);
let atr: number | null = null;
let prevClose: number | null = null;
let prevGap: number | null = null;
let bars = 0;
let held = 0;
let cooldown = 0;
let peakSinceEntry = 0;
const highs: number[] = [];

function onBar(bar: Bar): void {
  const c = Number(bar.c);
  const h = Number(bar.h);
  const l = Number(bar.l);
  stepEma(fast, c);
  stepEma(slow, c);
  stepEma(trend, c);
  const tr = prevClose === null ? h - l : Math.max(h - l, Math.abs(h - prevClose), Math.abs(l - prevClose));
  atr = atr === null ? tr : atr + (tr - atr) / ATR_PERIOD;
  prevClose = c;
  highs.push(h);
  if (highs.length > HIGH_WINDOW) highs.shift();
  bars++;
}

await runBars({
  onBatch(state: BarsState, batch) {
    const bar = batch.bars.find((b) => b.symbol === SYMBOL);
    if (bar === undefined) return [];
    onBar(bar);
    if (state.warmingUp) return [];
    if (cooldown > 0) cooldown--;
    const close = Number(bar.c);
    const gap = fast.value !== null && slow.value !== null ? fast.value - slow.value : null;
    const crossUp = gap !== null && prevGap !== null && gap > 0 && prevGap <= 0;
    prevGap = gap;
    const heldPos = state.positions.get(SYMBOL);
    const orders: (BuyInput | SellInput)[] = [];
    if (heldPos !== undefined && heldPos.qty > 0n) {
      held++;
      if (close > peakSinceEntry) peakSinceEntry = close;
      const value = state.value(SYMBOL, heldPos.qty);
      const tp = value * 10000n >= heldPos.cost * BigInt(10000 + TP_BPS);
      const sl = value * 10000n <= heldPos.cost * BigInt(10000 - SL_BPS);
      const trailStop = atr !== null && held >= MIN_HOLD && close < peakSinceEntry - STOP_ATR * atr;
      const trendBreak = held >= MIN_HOLD && gap !== null && gap < 0;
      if (tp || sl || trailStop || trendBreak) {
        orders.push({ side: 'sell', symbol: SYMBOL, qty: heldPos.qty, max_slippage_bps: MAX_SLIPPAGE_BPS });
        cooldown = COOLDOWN;
        held = 0;
      }
      return orders;
    }
    held = 0;
    if (bars < TREND || cooldown > 0 || trend.value === null) return orders;
    const trailingHigh = Math.max(...highs);
    const dipBps = trailingHigh > 0 ? ((trailingHigh - close) / trailingHigh) * 10000 : 0;
    const dipBuy = dipBps >= DIP_BPS;
    const trendBuy = crossUp && close > trend.value && dipBps >= DIP_BPS / 2;
    if (!dipBuy && !trendBuy) return orders;
    let spend = (state.equity * BigInt(Math.round(SIZE_FRAC * 10000))) / 10000n;
    const room = state.weightRoom(SYMBOL);
    if (spend > room) spend = room;
    if (spend > state.cash) spend = state.cash;
    if (spend >= BigInt(state.hello.fees.min_notional_quote_units) && spend > 0n) {
      orders.push({ side: 'buy', symbol: SYMBOL, notional_quote_units: spend, max_slippage_bps: MAX_SLIPPAGE_BPS });
      peakSinceEntry = close;
    }
    return orders;
  },
});
