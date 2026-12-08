# btc-ledger-dec8

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/jakwifiid78-png/btc-ledger-dec8/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/jakwifiid78-png/btc-ledger-dec8/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

An EMA trend-following trading bot for make.fun's BTC Ledger bounty: it trades ETH, SOL and RAY against BTC on 15-minute candles, entering 33% of holdings when the fast EMA crosses above the slow EMA and exiting on trend reversal, a 4% trailing stop or a 4% hard stop. Backtested score 1.053 BTC on the practice window. See [STRATEGY.md](STRATEGY.md).

## Run it

```sh
python3 main.py
```

It reads one JSON candle per line on stdin and writes one JSON decision per line on stdout (`{"action":"hold"}` or `{"action":"buy","pct":N}` / `{"action":"sell","pct":N}`), following the `agent-fun/btc-ledger/v1` line protocol.

---

<sub>Entered on [make.fun](https://make.fun/?ref=n0n6z7h3&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
