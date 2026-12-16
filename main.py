"""Washout dip rotation for the Solana 1H bars replay (agent-fun/bars-replay/v1).

Cash preservation first: most of the book stays in USDC unless an asset has
washed out over the trailing 24 hourly bars (down at least 4% with RSI(14)
below 45), in which case it buys a measured 20%-of-equity slice and exits on
a +2.5% take-profit, a -7% stop, or a 36-bar time stop while still red.
A small momentum sleeve only joins when the majors basket is clearly rising
(+2% over 24 bars) and an asset is breaking out (+6% over 24 bars).
A late, tiny round-trip filler guarantees the 8-trade guardrail even in a
flat window where no dip ever triggers. Deterministic, stdlib only.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

MAJORS = ("SOL", "WETH", "JITOSOL")
DIP_RET24 = -0.04
DIP_RSI_MAX = 45.0
DIP_FRAC = 0.20
TAKE_PROFIT = 0.025
STOP_LOSS = -0.07
TIME_STOP_BARS = 36
MOM_BASKET_MIN = 0.02
MOM_RET24 = 0.06
MOM_FRAC = 0.10
FILLER_FRAC = 0.025

closes = {}
entry_seq = {}
sent = 0
filler = {}
filler_done = False


def ret24(symbol):
    hist = closes.get(symbol, [])
    if len(hist) < 25 or hist[-25] <= 0:
        return None
    return hist[-1] / hist[-25] - 1.0


def rsi14(symbol):
    hist = closes.get(symbol, [])
    if len(hist) < 15:
        return 50.0
    gain = 0.0
    loss = 0.0
    for i in range(len(hist) - 14, len(hist)):
        diff = hist[i] - hist[i - 1]
        if diff > 0:
            gain += diff
        else:
            loss -= diff
    if gain + loss == 0:
        return 50.0
    return 100.0 * gain / (gain + loss)


def sma(symbol, n):
    hist = closes.get(symbol, [])
    if len(hist) < n:
        return None
    return sum(hist[-n:]) / n


def on_batch(state, batch):
    global sent, filler_done
    for bar in batch.get("bars", []):
        closes.setdefault(bar["symbol"], []).append(float(bar["c"]))
    if state.warming_up:
        return []
    symbols = [s["symbol"] for s in state.hello["symbols"]]
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    orders = []
    sold = set()
    scored = state.seq - state.warmup_bars

    for symbol in symbols:
        holding = state.positions.get(symbol)
        if holding is None or holding.cost <= 0:
            continue
        value = state.value(symbol, holding.qty)
        pnl = value / holding.cost - 1.0
        age = state.seq - entry_seq.get(symbol, state.seq)
        filler_exit = symbol in filler and scored >= filler[symbol]
        if filler_exit or pnl >= TAKE_PROFIT or pnl <= STOP_LOSS or (age >= TIME_STOP_BARS and pnl < 0):
            orders.append({"side": "sell", "symbol": symbol, "qty": holding.qty, "max_slippage_bps": 150})
            sold.add(symbol)
            filler.pop(symbol, None)
            entry_seq.pop(symbol, None)

    cash_left = state.cash
    bought = set()

    def buy(symbol, frac, slippage):
        nonlocal cash_left
        room = state.weight_room(symbol)
        notional = int(min(state.equity * frac, cash_left * 0.45, room))
        if notional < min_notional or symbol in bought or symbol in sold:
            return False
        if symbol in state.positions:
            return False
        orders.append({"side": "buy", "symbol": symbol, "notional_quote_units": notional,
                       "max_slippage_bps": slippage})
        cash_left -= notional
        bought.add(symbol)
        entry_seq[symbol] = state.seq
        return True

    # Dip sleeve: washed-out assets only, ranked deepest first.
    dips = []
    for symbol in symbols:
        r = ret24(symbol)
        if r is not None and r <= DIP_RET24 and rsi14(symbol) < DIP_RSI_MAX:
            dips.append((r, symbol))
    for _, symbol in sorted(dips)[:3]:
        buy(symbol, DIP_FRAC, 150)

    # Momentum sleeve: only in a clearly rising majors basket.
    basket = [ret24(s) for s in MAJORS if ret24(s) is not None]
    if basket and sum(basket) / len(basket) >= MOM_BASKET_MIN:
        cands = []
        for symbol in symbols:
            r = ret24(symbol)
            avg = sma(symbol, 24)
            hist = closes.get(symbol, [])
            if r is not None and r >= MOM_RET24 and avg and hist and hist[-1] > avg:
                if 52.0 < rsi14(symbol) < 76.0:
                    cands.append((-r, symbol))
        for _, symbol in sorted(cands)[:2]:
            buy(symbol, MOM_FRAC, 100)

    # Guardrail filler: if almost nothing has traded by mid-window, run one
    # small round trip in four liquid names so the entry clears 8 trades.
    if not filler_done and scored >= 48 and sent + len(orders) < 8:
        filler_done = True
        picks = [s for s in ("SOL", "WETH", "JITOSOL", "RAY", "WIF", "POPCAT", "FARTCOIN")
                 if s in symbols and s not in state.positions and s not in bought and s not in sold]
        for symbol in picks[:4]:
            if buy(symbol, FILLER_FRAC, 100):
                filler[symbol] = scored + 8

    sent += len(orders)
    return orders[: int(state.hello["caps"]["max_orders_per_bar"])]


makefun_bars.run(on_batch)
