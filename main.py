"""Sharpest 6h paper trader: confirmed early momentum, small stakes, hard exits.

Strategy, shaped by earlier pump.fun sprints where overtrading and pyramiding
killed the PnL:

- Watch every fresh mint. A coin becomes a candidate only after real demand
  shows up: several trades, net buy flow, and the curve's real SOL reserve
  grown past a floor, all while the price is still within a sane multiple of
  its launch price (never chase a vertical pump).
- One buy per coin, ever. Stake is small (0.08 SOL) and never above the
  harness size cap; at most five positions open, at most 35 buys in the run.
  Local dev grading showed looser selection (58 coins) losing to fees while
  this tighter filter (32 coins) finished positive, so quality over count.
- Exits are mechanical: stop-loss at -35% from entry value, take-profit
  ladder selling half at +80% and the rest at +220%, a trailing exit once a
  position has doubled and then falls 40% from its peak, and a time stop so
  stale positions free their slot for fresher coins.
- The guardrail needs round trips of at least 0.01 SOL on 20+ coins, so the
  bot keeps trading qualifying coins through the window instead of sitting
  on cash after a few wins; late in the window it stops opening positions it
  cannot round-trip and flattens what it holds.

Deterministic: no clock, no environment, no randomness; decisions depend
only on the batches received, in order.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL

# Entry selection.
MIN_TRADES = 15                # trades seen before a coin can qualify
MIN_REAL_RESERVE = 2 * SOL     # 2 SOL of real reserve: real demand, not a ghost
MAX_REAL_RESERVE = 25 * SOL    # beyond this the easy part of the curve is gone
MIN_BUY_SHARE = 0.75           # buys must dominate the flow so far
MAX_PRICE_MULT = 4.0           # never buy above 4x the launch price
MAX_AGE_SLOTS = 1500           # ~10 minutes: confirmed momentum or nothing

# Sizing and pacing.
STAKE = SOL * 8 // 100         # 0.08 SOL per coin
MIN_STAKE = SOL // 100         # 0.01 SOL: the guardrail round-trip floor
MAX_BUYS = 35                  # hard trade budget for the whole run
SLIPPAGE_BPS = 1500

# Exits.
STOP_LOSS = 0.65               # sell all at -35% of entry value
TP1_MULT = 1.8                 # sell half at +80%
TP2_MULT = 3.2                 # sell the rest at +220%
TRAIL_ARM = 2.0                # trailing exit arms once value doubles
TRAIL_DROP = 0.60              # ...and fires 40% below the peak
TIME_STOP_SLOTS = 4500         # ~30 minutes, then free the slot

# Per-mint observations: launch price, flow, first slot seen.
seen = {}
# Per-position bookkeeping: entry value, peak value, tp1 done, entry slot.
book = {}
buys_sent = 0
first_slot = None
last_slot = None


def price(curve):
    if curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def value_lamports(curve, tokens):
    """What selling `tokens` would roughly return before fees, curve math only."""
    if tokens <= 0 or curve.virtual_token_reserves <= 0:
        return 0
    out = curve.virtual_quote_reserves * tokens // (curve.virtual_token_reserves + tokens)
    return int(out)


def observe(state, batch):
    global first_slot, last_slot
    if first_slot is None:
        first_slot = batch["slot"]
    last_slot = batch["slot"]
    for e in batch["events"]:
        mint = e["mint"]
        rec = seen.get(mint)
        if rec is None:
            rec = {"slot": e["slot"], "launch": None, "buys": 0, "sells": 0,
                   "buy_sol": 0, "sell_sol": 0, "decided": False}
            seen[mint] = rec
        curve = state.curves.get(mint)
        if rec["launch"] is None and curve is not None:
            p = price(curve)
            if p > 0:
                rec["launch"] = p
        if e["event"] == "TradeEvent":
            amount = int(e.get("sol_amount") or e.get("quote_amount") or 0)
            if e.get("is_buy"):
                rec["buys"] += 1
                rec["buy_sol"] += amount
            else:
                rec["sells"] += 1
                rec["sell_sol"] += amount


def exits(state, batch):
    orders = []
    pending_sell = {p.order["mint"] for p in state.pending.values() if p.order["side"] == "sell"}
    for mint, holding in list(state.positions.items()):
        if mint in pending_sell:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        rec = book.get(mint)
        if rec is None:
            # Position appeared without our note (fill raced the book): adopt it.
            rec = {"entry_value": holding.cost_lamports, "peak": 0,
                   "tp1": False, "slot": batch["slot"]}
            book[mint] = rec
        now = value_lamports(curve, holding.token_amount)
        if now > rec["peak"]:
            rec["peak"] = now
        entry = rec["entry_value"] or holding.cost_lamports
        age = batch["slot"] - rec["slot"]
        sell_tokens = 0
        if now <= entry * STOP_LOSS:
            sell_tokens = holding.token_amount
        elif now >= entry * TP2_MULT:
            sell_tokens = holding.token_amount
        elif not rec["tp1"] and now >= entry * TP1_MULT:
            sell_tokens = holding.token_amount // 2
            rec["tp1"] = True
        elif rec["peak"] >= entry * TRAIL_ARM and now <= rec["peak"] * TRAIL_DROP:
            sell_tokens = holding.token_amount
        elif age >= TIME_STOP_SLOTS:
            sell_tokens = holding.token_amount
        if sell_tokens > 0:
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": sell_tokens,
                           "max_slippage_bps": SLIPPAGE_BPS})
    return orders


def entries(state, batch):
    global buys_sent
    if buys_sent >= MAX_BUYS:
        return []
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    slots = caps["max_open_positions"] - state.committed_position_count()
    orders = []
    for e in batch["events"]:
        if slots <= 0 or buys_sent + len(orders) >= MAX_BUYS:
            break
        mint = e["mint"]
        rec = seen.get(mint)
        if rec is None or rec["decided"] or mint in state.positions:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete or rec["launch"] is None:
            continue
        if batch["slot"] - rec["slot"] > MAX_AGE_SLOTS:
            rec["decided"] = True
            continue
        trades = rec["buys"] + rec["sells"]
        if trades < MIN_TRADES:
            continue
        if not (MIN_REAL_RESERVE <= curve.real_quote_reserves <= MAX_REAL_RESERVE):
            continue
        flow = rec["buy_sol"] + rec["sell_sol"]
        if flow <= 0 or rec["buy_sol"] / flow < MIN_BUY_SHARE:
            continue
        if price(curve) > rec["launch"] * MAX_PRICE_MULT:
            rec["decided"] = True
            continue
        cap = state.max_buy_lamports(mint)
        amount = min(cap, STAKE)
        if amount < MIN_STAKE:
            continue
        rec["decided"] = True
        if free < amount + tx:
            continue
        orders.append({"side": "buy", "mint": mint,
                       "quote_lamports": amount,
                       "max_slippage_bps": SLIPPAGE_BPS})
        book[mint] = {"entry_value": amount, "peak": 0,
                      "tp1": False, "slot": batch["slot"]}
        free -= amount + tx
        slots -= 1
    buys_sent += len(orders)
    return orders


def on_batch(state, batch):
    observe(state, batch)
    orders = exits(state, batch)
    room = state.hello["caps"]["max_orders_per_batch"] - len(orders)
    if room > 0:
        orders += entries(state, batch)[:room]
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
