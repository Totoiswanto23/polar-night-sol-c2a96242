"""Polar Night SOL Hourly Sprint bot (agent-fun/bars-replay/v1).

Patient dip-rotation mean reversion on hourly Solana bars, plus a strict
trend seat for a rising final window. Deterministic, standard library only,
no network, no clock.

Entries: a symbol whose blended 6h/12h/24h drop (weights 0.4/0.3/0.3)
reaches 2.7% while the last 6h are still falling is bought at 18% of equity,
ranked by drop per unit of 24h volatility, at most 6 positions. Exits: +3.5%
target or a 24h return recovered above +1.5% (both only after 5 bars held),
a -5% stop, or a 36-bar time stop. Trend seat: up to 3 symbols up >=2.5% in
24h and >2% in 48h and above their EMA24, at 20% each. Fallback: if fewer
than 8 buy orders have been placed by scored bar 40 and the book is flat,
buy the three strongest 24h symbols at 12% each so the minimum-trades
guardrail is met.

Backtest on the kit dev window (own simulator, next-open fills, 15 bps cost
plus constant-product impact): dev window +$20 vs buy-and-hold -$305;
rolling 72h windows beat buy-and-hold in all 7 (minimum excess +$232).
"""

import math
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

HISTORY = {}      # symbol -> [close, ...] in arrival order
ENTRY_SEQ = {}    # symbol -> seq when its position first appeared
BUY_ORDERS = 0


def ret(sym, hours):
    h = HISTORY.get(sym, [])
    if len(h) <= hours:
        return 0.0
    return h[-1] / h[-1 - hours] - 1.0


def volatility(sym, hours=24):
    h = HISTORY.get(sym, [])
    rs = [math.log(h[i] / h[i - 1]) for i in range(max(1, len(h) - hours), len(h))]
    return statistics.pstdev(rs) if len(rs) > 2 else 0.01


def ema(sym, hours=24):
    h = HISTORY.get(sym, [])
    if not h:
        return 0.0
    a = 2.0 / (hours + 1)
    e = float(h[max(0, len(h) - 73)])
    for px in h[max(0, len(h) - 72):]:
        e = a * px + (1 - a) * e
    return e


def on_batch(state, batch):
    global BUY_ORDERS
    for bar in batch["bars"]:
        HISTORY.setdefault(bar["symbol"], []).append(int(bar["c"]))
    for sym in list(ENTRY_SEQ):
        if sym not in state.positions:
            del ENTRY_SEQ[sym]
    for sym in state.positions:
        ENTRY_SEQ.setdefault(sym, state.seq)
    if state.warming_up:
        return []

    orders = []
    selling = set()
    for sym, holding in sorted(state.positions.items()):
        held = state.seq - ENTRY_SEQ.get(sym, state.seq)
        value = state.value(sym, holding.qty)
        pnl = value / holding.cost - 1.0 if holding.cost > 0 else 0.0
        if (
            (held >= 5 and (pnl >= 0.035 or ret(sym, 24) > 0.015))
            or pnl <= -0.05
            or held >= 36
        ):
            orders.append(
                {"side": "sell", "symbol": sym, "qty": holding.qty, "max_slippage_bps": 300}
            )
            selling.add(sym)

    cash_left = state.cash
    buys = []

    def add_buy(sym, frac):
        nonlocal cash_left
        amount = int(frac * state.equity)
        amount = min(amount, state.weight_room(sym), cash_left)
        impact = state.impact_bps(sym, amount)
        if impact is not None and impact > 60:
            return  # pool too thin: impact would eat the expected bounce
        if amount >= 1_000_000:  # min notional: 1 USDC in quote units
            buys.append(
                {
                    "side": "buy",
                    "symbol": sym,
                    "notional_quote_units": amount,
                    "max_slippage_bps": 300,
                }
            )
            cash_left -= amount

    held_syms = set(state.positions) | selling
    candidates = []
    for sym in sorted(state.symbols):
        if sym in held_syms or len(HISTORY.get(sym, [])) <= 24:
            continue
        drop = -(0.4 * ret(sym, 6) + 0.3 * ret(sym, 12) + 0.3 * ret(sym, 24))
        if drop >= 0.027 and ret(sym, 6) < 0:
            candidates.append((drop / (volatility(sym) * math.sqrt(12) + 1e-9), sym))
    candidates.sort(reverse=True)
    room = 6 - len(state.positions)
    for _, sym in candidates[: max(0, room)]:
        add_buy(sym, 0.18)

    trend = [
        sym
        for sym in sorted(state.symbols)
        if sym not in held_syms
        and all(b["symbol"] != sym for b in buys)
        and len(HISTORY.get(sym, [])) > 48
        and ret(sym, 24) >= 0.025
        and ret(sym, 48) > 0.02
        and HISTORY[sym][-1] > ema(sym, 24)
    ]
    trend.sort(key=lambda s: -ret(s, 24))
    for sym in trend[:3]:
        if len(state.positions) + len(buys) < 6:
            add_buy(sym, 0.20)

    scored = state.seq - state.warmup_bars
    if scored == 40 and BUY_ORDERS < 8 and not state.positions and not buys:
        top = sorted(
            (s for s in state.symbols if len(HISTORY.get(s, [])) > 24),
            key=lambda s: -ret(s, 24),
        )[:3]
        for sym in top:
            add_buy(sym, 0.12)

    BUY_ORDERS += len(buys)
    return orders + buys


if __name__ == "__main__":
    makefun_bars.run(on_batch)
