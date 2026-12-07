# BTC Ledger R3 — SPEC / build record

## Competition

`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`, $50 pool
(1st $30 / 2nd $14 / 3rd $6), FREE. Entries close 11 Dec 2026 19:00 WIB;
final window 11–14 Dec (unseen 3 days); result due 5 Jan 2027.
Repo: `Ajot00/btc-ledger-r3`.

## Standing entry (the bar)

`01a24adc` "Correlated Rally Rider", repo `Ajot00/btc-ledger-rally-rider`.
Grade-local practice: **score 1.048800, final 1.068135 BTC, worst DD 1.81%
(18,101 ppm), 1 trade**. Submit gate (hard): new bot must beat it on ALL
three — higher score, higher final BTC, drawdown not worse — or do not submit.

## Strategy (from scratch, not a tweak of the Rider)

"Split Rally Rider": correlated-rally entry (all three assets clear +1.50%
24-step return on two consecutive closes) split 70% ETH / 30% RAY, plus a
take-profit trim (sell 30% of holdings when a held asset rises 7% above its
entry close), no trailing stop. main.py was written fresh in-session; the
Rider's STRATEGY.md/diagnosis were read for reference only, its main.py was
never read. Simulator (`btc-ledger-r3-dev/sim.py`) replicates the kit's
`LedgerEngine` exactly and was validated by reproducing the Rider's numbers
to the unit (score 1.048800, final 1.068135, DD 18,101 ppm).

## Tuning history (3 rounds)

- **Round 1 — trailing stop:** entry 150 bp + stops 100/150 bp: score
  ≈ 0.99, churn 3–9 trades. Mid-rally pullbacks whipsaw stops. STOP left at 0.
  Also found + fixed an indexing bug: others' returns must end at step k−1
  (absolute step index), not "one back from each asset's latest close"
  (line-arrival order makes those differ). After the fix, ETH-only/no-exit
  reproduces the Rider exactly (1.048800).
- **Round 2 — splits + take-profit:** 3-way splits all below bar (best
  40/20/40: 1.047626); ETH/RAY splits beat on score but not final+DD
  together; TP at +3–6% beats score but final below bar. Best of round:
  ETH100 TP+700 × 33% — 1.049644 / 1.065998 / 15341 (score beats, final fails).
- **Round 3 — plateau + combination:** TP 700–750 bp identical (plateau, not
  a spike); slices 20–30% all beat; 70/0/30 + TP+700 × 25% = 1.059732 /
  1.072167 / 11598; **70/0/30 + TP+700 × 30% = 1.061268 / 1.072830 / 10777,
  4 trades — LOCKED**. 60/0/40 + TP700 × 25% also beats (1.059532). STOP150
  on the combination collapses to 1.027645 — stops stay out.
  Slice size is monotone on practice (x50% → 1.055314 for ETH100), so the
  30% slice is a deliberate middle, not the practice maximum: it banks a
  meaningful portion near the top while keeping 70% riding if the unseen
  rally extends further.

## Final numbers (offline simulator, exact LedgerEngine replica)

| | Score | Final BTC | Worst DD | Trades |
|---|---|---|---|---|
| Bar (Rider 01a24adc) | 1.048800 | 1.068135 | 1.81% | 1 |
| **R3 (locked)** | **1.061268** | **1.072830** | **1.08%** | **4** |
| Margin | +0.012468 | +0.004695 | −0.73 pp | |

Walk-forward: split A (steps 0–143, chop only) — 1.000000, 0 trades, no
false entry. Split B (144–287) — same as full window. Gate: PASS on all
three (score, final, DD).

## Grade-local verification (kit process driver)

To be filled after running:
`node cli/makefun.mjs grade-local --kit . --bot <repo> --driver process`
with workspace Python 3.13. Expected: score 1.061268 (practice score from the
two grade-local runs).

## Submit route

Follow the Rally Rider precedent (bundle route, `--recording`, declarations
`--mcp none --harness Muse --provider Meta --model muse-spark-1.3 --effort
default`). Re-verify quota live before submitting (was can_submit true,
day 5/5, hard 38/40 at 17:50 WIB 7 Dec). On submit: report immediately,
repoint watch cron `make-fun-btc-ledger-submission-watch` to the new id
(verify via cron.view), update the watch goal file. Claim code ONLY in the
new submit dir's SUBMIT.log (mode 600), never printed.

## Honest odds

Practice top 10 is non-causal (top entries sit at 99% of the
perfect-foresight oracle and hardcode the practice schedule); the genuine
causal frontier is ~1.07. This bot sits at 1.061 on practice — a real but
small edge over the standing entry, built on risk controls (split + trim)
rather than a fitted schedule. On the unseen final it should be at least
the Rider (trim simply never fires in a weak rally) and better when the
window rallies then fades. No guarantee of a prize; top 3 pays $30/$14/$6.
