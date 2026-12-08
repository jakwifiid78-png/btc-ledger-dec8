# BTC Ledger — Strategy

## The game

The bot trades ETH, SOL and RAY against BTC on 15-minute candles (Dec 11–14
2026, 288 steps). It starts with 1 BTC of paper money, pays 0.3% per trade,
and every trade must be at least 20% of total holdings. Orders fill at the
open of the asset's next candle. The score is final BTC × (1 − worst
drawdown), so a loss hurts twice: once in the final balance, once in the
drawdown. The entry is `main.py` (Python 3, standard library only), speaking
the `agent-fun/btc-ledger/v1` line protocol: one JSON candle in, one JSON
decision out (`hold`, or `buy`/`sell` with a whole-number `pct` 20–100).

## The bot

Per asset, independently:

1. **Indicators.** Fast EMA (16 candles = 4h) and slow EMA (32 candles = 8h)
   of the close. Prices are exact integers (pBTC); the EMAs are floats used
   only for signals, never for money math.
2. **Entry.** After a 32-candle warmup, buy 33% of estimated total holdings
   when the fast EMA is above the slow EMA. Estimated total holdings = BTC
   balance + positions at their latest closes. The bot tracks its own ledger
   (balance, quantities, pending fills) so the three buys together never
   exceed the BTC actually available.
3. **Exit.** Sell the whole position when any of these fires:
   - the fast EMA falls 0.5% below the slow EMA (trend reversal, with a
     hysteresis band so noise does not flip it),
   - the close falls 4% under the peak since entry (trailing stop),
   - the close falls 4% under the entry close (hard stop).
4. **Cooldown.** After an exit, wait 8 candles before re-entering the same
   asset. This kills whipsaw churn: each round trip costs 0.6% in fees.

## Why this shape

- The kit's own momentum baseline flips on every candle (buy on an up candle,
  sell on a down candle). On the practice window it makes 440 trades, loses
  21% to drawdown and scores **0.62**.
- A plain buy-and-hold of all three assets scores 1.05 on the practice
  window but only 0.82 on its mirror image (a down window), because it rides
  every drop to the bottom.
- This bot scores **1.053** on the practice window (final 1.078 BTC, worst
  drawdown 2.3%, 5 trades) and **0.918** on the mirrored down window (final
  0.963 BTC) — better than buy-and-hold on both, because the wide stops let
  it ride a real rally and cut a real fall.

## Determinism

No randomness, no wall clock, no network, no floats in money math. The same
input lines always give the same decisions, so the two grading runs agree.
