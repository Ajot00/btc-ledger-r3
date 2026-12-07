"""Split Rally Rider — BTC Ledger bot (Python 3.13, stdlib only).

Strategy class: correlated-rally rider that SPLITS the all-in entry across the
assets and BANKS part of the gain. Genuinely different from a single-asset
buy-and-hold rally rider in two ways:

1. SPLIT ENTRY: when the correlated-rally signal fires, it buys every
   confirming asset at once (a share of total holdings each), instead of
   100% in the first asset whose line triggers. The three assets rally
   together but their pullbacks do not coincide, so the blended position's
   worst drawdown is shallower than any single asset's — and the score is
   final BTC times (1 - worst drawdown), so a shallower drawdown is worth
   as much as extra BTC.
2. TAKE-PROFIT TRIM: once a held asset's close rises TP_BP above its entry
   close, it sells TP_PCT of total holdings in that asset, banking part of
   the rally. The rest keeps riding. If the window later fades (as the
   practice window does after its peak), only the unbanked remainder feels it.

Entry signal, on an asset's line (all integer math, no floats, no randomness):
the asset's 24-step (6h) return clears ENTRY_BP on this close AND on the
previous close, AND each other asset's 24-step return through the PREVIOUS
step also clears ENTRY_BP (a rally is a correlated event; a lone asset
spiking in the chop is noise). Then buy SPLIT[asset]% of total holdings in
that asset. An asset is bought at most once per entry round.

Optional trailing-stop exit per held asset (STOP_BP = 0 disables it): sell
100% of the asset when its close falls STOP_BP below its peak close since
entry. After an exit, re-entry only on a new high above the exit peak
(REENTER = "new_high") or never.

The bot models its own ledger exactly (BTC balance, positions, pending orders
fill at the next candle's open, 0.3% fee) so its total-holdings E matches
the replay's at every decision. Pure function of the lines seen.

Tuned offline on the practice window with walk-forward splits (see SPEC.md);
parameters below are the tuned values.
"""

import json
import sys

ENTRY_BP = 150
LOOKBACK = 24
SPLIT = {"ETH": 70, "SOL": 0, "RAY": 30}
TP_BP = 700
TP_PCT = 30
STOP_BP = 0
REENTER = "new_high"
ASSETS = ("ETH", "SOL", "RAY")
STEP_MS = 15 * 60_000
PBTC = 10 ** 12
HOLD = {"action": "hold"}


def _after_fee(x):
    return (x * 9970) // 10000


def _value(qty, price):
    return (qty * price) // PBTC


class Bot:
    def __init__(self, entry_bp=ENTRY_BP, split=None, tp_bp=TP_BP, tp_pct=TP_PCT,
                 stop_bp=STOP_BP, reenter=REENTER):
        self.entry_bp = entry_bp
        self.split = dict(split if split is not None else SPLIT)
        self.tp_bp = tp_bp
        self.tp_pct = tp_pct
        self.stop_bp = stop_bp
        self.reenter = reenter
        self.closes = {a: [] for a in ASSETS}
        self.btc = PBTC
        self.pos = {a: 0 for a in ASSETS}
        self.pending = {}  # asset -> ("buy", spend, t) | ("sell", qty, t)
        self.entry_close = {}
        self.peak = {}
        self.tp_taken = set()
        self.exit_peak = {}

    def _equity(self):
        e = self.btc
        for a in ASSETS:
            if self.pos[a] > 0:
                e += _value(self.pos[a], self.closes[a][-1])
        return e

    def _ret24_at(self, asset, j):
        """24-step return in bp ending at step j (absolute step index)."""
        cs = self.closes[asset]
        return cs[j] * 10000 // cs[j - LOOKBACK] - 10000

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
        if asset not in ASSETS or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        o, k = int(open_), int(close)
        self.closes[asset].append(k)
        # Settle a pending order for this asset: it filled at this candle's open
        # only when this is the very next step; a later line means it was rejected.
        pend = self.pending.get(asset)
        if pend is not None:
            if t == pend[2] + STEP_MS:
                if pend[0] == "buy":
                    qty = (_after_fee(pend[1]) * PBTC) // o
                    if qty > 0:
                        self.btc -= pend[1]
                        self.pos[asset] += qty
                        self.entry_close[asset] = k
                        self.peak[asset] = k
                else:
                    gross = _value(pend[1], o)
                    self.btc += _after_fee(gross)
                    self.pos[asset] -= pend[1]
                    if self.pos[asset] == 0:
                        self.exit_peak[asset] = self.peak.get(asset)
                        self.entry_close.pop(asset, None)
                        self.peak.pop(asset, None)
            del self.pending[asset]
        # Per-asset exit: trailing stop, then take-profit trim.
        if self.pos[asset] > 0:
            if k > self.peak[asset]:
                self.peak[asset] = k
            if self.stop_bp and k * 10000 < self.peak[asset] * (10000 - self.stop_bp):
                want = self._equity()
                qty = min((want * PBTC) // k, self.pos[asset])
                if qty > 0:
                    self.pending[asset] = ("sell", qty, t)
                    return {"action": "sell", "pct": 100}
            elif (self.tp_bp and asset not in self.tp_taken
                    and k * 10000 >= self.entry_close[asset] * (10000 + self.tp_bp)):
                self.tp_taken.add(asset)
                want = (self._equity() * self.tp_pct) // 100
                qty = min((want * PBTC) // k, self.pos[asset])
                if qty > 0:
                    self.pending[asset] = ("sell", qty, t)
                    return {"action": "sell", "pct": self.tp_pct}
        # Correlated-rally entry for this asset (once per round). Step index k is
        # this line's step; the trigger asset must clear on closes ending at k
        # and k-1, each other asset on its return ending at k-1 (its line may
        # not have arrived yet this step, but its k-1 close is known).
        if self.pos[asset] == 0 and asset not in self.pending and self.split.get(asset, 0) > 0:
            k = len(self.closes[asset]) - 1
            if k >= LOOKBACK + 1 and all(len(self.closes[a]) >= k for a in ASSETS):
                if self._ret24_at(asset, k) >= self.entry_bp and self._ret24_at(asset, k - 1) >= self.entry_bp:
                    others_ok = all(self._ret24_at(b, k - 1) >= self.entry_bp for b in ASSETS if b != asset)
                    if others_ok:
                        if asset in self.exit_peak:
                            if self.reenter == "never":
                                return HOLD
                            if self.reenter == "new_high" and k <= self.exit_peak[asset]:
                                return HOLD
                        spend = (self._equity() * self.split[asset]) // 100
                        self.pending[asset] = ("buy", spend, t)
                        return {"action": "buy", "pct": self.split[asset]}
        return HOLD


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
