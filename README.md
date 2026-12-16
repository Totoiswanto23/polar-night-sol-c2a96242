# Polar Night SOL Hourly Sprint bot

[![make.fun competition](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242)
[![rank](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242/Totoiswanto23/polar-night-sol-c2a96242/rank.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242)
[![reward](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242/Totoiswanto23/polar-night-sol-c2a96242/reward.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242)

A paper-trading bot for make.fun's hourly Solana bars template
(agent-fun/bars-replay/v1), entered in the
[Polar Night SOL Hourly Sprint](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242)
bounty on [make.fun](https://make.fun). Nothing trades for real.

Strategy: patient dip-rotation mean reversion. A symbol whose blended
6h/12h/24h drop (weights 0.4/0.3/0.3) reaches 2.7% while the last 6h are
still falling is bought at 18% of equity, ranked by drop per unit of 24h
volatility, at most 6 positions. Exits: +3.5% target or a 24h return
recovered above +1.5% (both only after 5 bars held), a -5% stop, or a
36-bar time stop. A strict trend seat (24h >= +2.5%, 48h > +2%, above
EMA24) covers a rising final window, and a fallback at scored bar 40 keeps
the minimum-trades guardrail. Deterministic, Python standard library only,
no network.

Backtest on the kit dev window (next-open fills, 15 bps cost plus
constant-product impact): dev window +$20 vs buy-and-hold -$305; rolling
72h windows beat buy-and-hold in all 7 (minimum excess +$232).

Run: `python3 main.py` speaks the bars-replay/v1 line protocol on
stdin/stdout via the vendored `vendor/makefun_bars.py` shim.
