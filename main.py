# BTC Ledger bot: slow EMA trend-following on alt/BTC 15-minute candles.
#
# Protocol (agent-fun/btc-ledger/v1): one JSON candle line in on stdin, exactly one
# JSON decision out on stdout per line, nothing else on either stream.
#   In:  {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
#        Prices are integer strings in pBTC (10^-12 BTC) per whole unit.
#   Out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}, N whole 20..100.
# Orders fill at the open of the asset's next candle, with a 0.3% fee. The score is
# final BTC times (1 - worst drawdown), so entries are selective and exits are quick.
#
# Strategy (per asset, independent), tuned on the practice window (Dec 1-4 2026)
# and on its mirror image (a synthetic down window) with an exact replay of the
# kit's ledger:
#   - Track fast (16) and slow (32) EMAs of the close. After a 32-candle warmup,
#     enter 33% of total holdings when the fast EMA is above the slow EMA.
#   - Hold through noise: exit only when the fast EMA falls 0.5% below the slow
#     EMA, or the close falls 4% under the peak since entry (trailing stop), or
#     4% under the entry close (hard stop). No trailing stop tighter than 4%: the
#     kit's own momentum baseline flips on every candle and scores 0.62 on the
#     practice window, while this bot scores 1.05 there and 0.92 on the mirrored
#     down window (buy-and-hold scores 1.05 / 0.82 on the same two windows).
#   - After an exit, wait 8 candles before re-entering (kills whipsaw churn:
#     every round trip costs 0.6% in fees).
#   - The bot tracks its own ledger (BTC balance, quantities, pending fills) so
#     buy sizes never exceed the BTC actually available; sizes are a share of
#     estimated total holdings (BTC + positions at latest closes).
#
# Deterministic: no randomness, no wall clock, no network; identical input lines
# give identical decisions, so the two grading runs agree.

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
HOLD = {"action": "hold"}

PARAMS = {
    "fast": 16,           # fast EMA length in candles (15 min each)
    "slow": 32,           # slow EMA length in candles
    "warmup": 32,         # candles of history before the first entry
    "buy_pct": 33,        # percent of total holdings spent per entry
    "entry_band": 0.0,    # entry needs fast EMA above slow EMA by this %
    "exit_band": 0.5,     # exit when fast EMA falls this % below slow EMA
    "trail_pct": 4.0,     # trailing stop: exit if close < peak * (1 - trail%)
    "hard_stop_pct": 4.0, # hard stop: exit if close < entry * (1 - hard%)
    "cooldown": 8,        # candles to wait after an exit before re-entering
}


def after_fee(x):
    return (x * 9970) // 10000


class AssetState:
    __slots__ = ("ema_fast", "ema_slow", "count", "qty", "entry", "peak",
                 "pending", "cooldown_until")

    def __init__(self):
        self.ema_fast = None
        self.ema_slow = None
        self.count = 0
        self.qty = 0            # units held, in 10^-12 units
        self.entry = 0          # close (pBTC) at the entry decision
        self.peak = 0           # highest close since entry
        self.pending = None     # (side, amount, t) amount: spend pBTC or qty
        self.cooldown_until = -1


class Bot:
    def __init__(self, params=None):
        self.p = dict(PARAMS)
        if params:
            self.p.update(params)
        self.btc = PBTC          # 1 BTC of paper money, in pBTC
        self.assets = {}
        self.latest = {}         # asset -> latest close (pBTC)
        self.step = -1
        self.last_t = None

    def _asset(self, name):
        st = self.assets.get(name)
        if st is None:
            st = AssetState()
            self.assets[name] = st
        return st

    def _pending_buy_spend(self):
        return sum(st.pending[1] for st in self.assets.values()
                   if st.pending is not None and st.pending[0] == "buy")

    def equity_estimate(self):
        e = self.btc
        for name, st in self.assets.items():
            if st.qty > 0:
                e += (st.qty * self.latest[name]) // PBTC
        return e

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset = c.get("asset")
        t = c.get("t")
        open_ = c.get("open")
        close = c.get("close")
        if not isinstance(asset, str) or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        o = int(open_)
        k = int(close)
        if o <= 0 or k <= 0:
            return HOLD

        if self.last_t is None or t != self.last_t:
            self.step += 1
            self.last_t = t
        st = self._asset(asset)
        self.latest[asset] = k

        # A pending order decided on this asset's previous line filled at this
        # candle's open, but only when this is the very next step; otherwise the
        # replay rejected it (no candle at the next step) and it is dropped.
        pend = st.pending
        if pend is not None:
            side, amount, pt = pend
            st.pending = None
            if t == pt + STEP_MS:
                if side == "buy":
                    q = (after_fee(amount) * PBTC) // o
                    if q > 0:
                        self.btc -= amount
                        st.qty += q
                else:
                    gross = (amount * o) // PBTC
                    self.btc += after_fee(gross)
                    st.qty -= amount

        p = self.p
        # Update indicators with this close.
        if st.ema_fast is None:
            st.ema_fast = float(k)
            st.ema_slow = float(k)
        else:
            af = 2.0 / (p["fast"] + 1)
            aslow = 2.0 / (p["slow"] + 1)
            st.ema_fast += af * (k - st.ema_fast)
            st.ema_slow += aslow * (k - st.ema_slow)
        st.count += 1

        if st.qty > 0:
            if k > st.peak:
                st.peak = k
            # Exit: trend flipped past the hysteresis band, trailing stop hit,
            # or hard stop hit. Any of these sells the whole position at the
            # next candle's open; the 0.3% fee is priced into the wide bands.
            if (st.ema_fast < st.ema_slow * (1.0 - p["exit_band"] / 100.0)
                    or k < st.peak * (1.0 - p["trail_pct"] / 100.0)
                    or k < st.entry * (1.0 - p["hard_stop_pct"] / 100.0)):
                st.cooldown_until = self.step + p["cooldown"]
                st.entry = 0
                st.peak = 0
                e = self.equity_estimate()
                q = (e * PBTC) // k
                if q <= 0:
                    return HOLD
                q = min(q, st.qty)
                st.pending = ("sell", q, t)
                return {"action": "sell", "pct": 100}
            return HOLD

        # Not holding: consider an entry once warmed up and off cooldown.
        if (st.count < p["warmup"] or self.step < st.cooldown_until
                or st.ema_fast <= st.ema_slow * (1.0 + p["entry_band"] / 100.0)):
            return HOLD
        e = self.equity_estimate()
        spend = (e * p["buy_pct"]) // 100
        free = self.btc - self._pending_buy_spend()
        if spend > free:
            spend = free
            if spend <= 0:
                return HOLD
            pct = (spend * 100) // e
            if pct < 20:
                return HOLD
        else:
            pct = p["buy_pct"]
        st.pending = ("buy", spend, t)
        st.entry = k
        st.peak = k
        return {"action": "buy", "pct": pct}


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
