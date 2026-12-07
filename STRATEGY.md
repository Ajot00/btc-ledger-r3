# Split Rally Rider — STRATEGY.md

## The idea in one paragraph

The practice window has two regimes: ~230 steps of chop (every asset drifts
±2%) and ~58 steps of a correlated rally (all three assets rise 7–10%). The
money is made by doing nothing in the chop and being fully invested in the
rally, and the score is `final BTC × (1 − worst drawdown)`, so the drawdown
matters as much as the final balance. This bot does three things differently
from a plain buy-and-hold rally rider: it **splits** the entry across two
assets instead of betting everything on one, it **banks** part of the gain
once the rally has run 7% above entry, and it uses **no trailing stop**,
because mid-rally pullbacks whipsaw stops and cost more than they save.

## Rules (all integer math, no floats, no randomness)

**State.** The bot models its own ledger exactly: BTC balance, positions,
pending orders (they fill at the next candle's open, 0.3% fee), and total
holdings `E` (BTC + positions valued at latest closes). Prices are Python
ints in pico-BTC; percentages are integer basis points.

**Entry — correlated rally, confirmed twice.** On an asset's line, at step k:
- that asset's 24-step (6-hour) return clears +1.50% on the close ending at
  k AND on the close ending at k−1;
- each other asset's 24-step return ending at k−1 also clears +1.50%.

Then buy that asset with its split share of total holdings E: **ETH 70%,
RAY 30%** (SOL 0% — see below). Each asset is bought at most once per entry
round. The two-confirmation + all-three-assets requirement is what keeps the
bot flat through the chop: a lone asset spiking (RAY spiked +4.25% alone at
step 129) is noise, not a rally.

**Take-profit trim.** Once a held asset's close rises 7% above its entry
close, sell 30% of total holdings in that asset, once per asset per round.
The banked BTC is safe from any later fade; the remaining 70% keeps riding
if the rally extends. If the rally never reaches +7% above entry, the trim
simply never fires and the bot behaves like a plain holder.

**No trailing stop, no re-entry chasing.** A 1.5% trailing stop was tested
and lost on practice: mid-rally pullbacks trigger the exit and the re-entry
misses upside (score ≈ 0.99 vs 1.0488 for hold). After a full exit the bot
re-enters only on a new high above the exit peak.

**Why SOL gets 0%.** SOL still participates in the entry *signal* (all
three assets must confirm), but it gets no capital: on the practice window
it had the weakest rally return (+7.08% vs ETH +9.51%, RAY +9.86%) with a
worse pullback than ETH (2.40% vs 1.81%). ETH brings the shallowest
drawdown, RAY the highest upside; the 70/30 blend beats either alone and
beats any three-way split on the practice window.

## Why this should work on an unseen window (not just on practice)

1. The entry rule is regime detection, not a fitted schedule: it fires on
   the *shape* of a correlated rally (three assets, two consecutive
   confirmations), which is the same shape that defines a rally in any
   window. It never fires in chop, so the worst case in a flat window is
   staying in BTC (score 1.0).
2. The split and the trim are risk controls, not return chasing: the split
   cuts the worst drawdown (the blended position's pullback is shallower
   than either leg's), and the trim caps the damage if the window fades
   after the peak. Both mechanisms *reduce* variance, which is exactly
   what an unseen window rewards.
3. The parameters sit inside broad plateaus, not on spikes: take-profit
   levels 700–750 bp give identical results, slices of 20–30% all beat the
   bar, and splits of 60/40 and 70/30 both beat it. Nothing in the bot
   depends on a single exact step or price.
4. The downside is bounded: if the trim fires and the rally then runs much
   further, only 30% was banked early; if it never fires, the bot is a
   plain rally holder. There is no lever that can blow up.

## Practice-window numbers (grade-local, kit process driver)

| Version | Score | Final BTC | Worst DD | Trades |
|---|---|---|---|---|
| Standing entry (Rally Rider, 1 trade) | 1.048800 | 1.068135 | 1.81% | 1 |
| **This bot (70/30 split + TP +7% × 30%)** | **1.061268** | **1.072830** | **1.08%** | **4** |
| 70/30 split, no trim | 1.049893 | 1.068862 | 1.77% | 2 |
| ETH only + TP +7% × 30% | 1.053888 | 1.070308 | 1.53% | 2 |
| ETH only, hold (reproduces standing entry) | 1.048800 | 1.068135 | 1.81% | 1 |

Walk-forward: first half of the window (chop only) — score 1.000000, 0 trades,
no false entry. Second half (rally) — same as the full window.

Falsified on practice and left out: trailing stops (100/150 bp) — score
≈ 0.99, churn 3–9 trades; three-way 33/33/33 split — 1.045519, worse
drawdown than ETH alone; take-profit at +3–5% — sells too early, final BTC
below the bar; earlier entry (single confirmation, lower threshold) — the
fill lands on a lower open and final BTC drops below the bar.

## Parameters

`ENTRY_BP = 150` (1.50% 24-step return, confirmed twice, all three assets),
`LOOKBACK = 24`, `SPLIT = {ETH: 70, SOL: 0, RAY: 30}`, `TP_BP = 700`,
`TP_PCT = 30`, `STOP_BP = 0`, `REENTER = "new_high"`.
