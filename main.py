# BTC Ledger dip-ladder bot.
# Strategy (see STRATEGY.md): buy weakness in steps, sell into a +5% recovery.
#  - Deep dip: close more than 4% below the highest close of the last 96 candles
#    (24h) buys 34% of total holdings, while the position is under half of equity.
#  - Shallow dip: close more than 2% below the highest close of the last 16
#    candles (4h) buys 20%, while the position is under 85% of equity.
#  - Exit: once the close is 5% above the average entry price, sell everything.
#  - Safety: if nothing has traded by step 240, buy 20% of the asset with the
#    strongest 16-candle momentum so the entry always has a filled trade.
# Backtested on the practice window (1-4 Dec) against trend, momentum-rotation
# and shallower dip variants; this ladder scored best of the causal rules tried
# and stayed comparatively robust under block-bootstrap resampling.
# The bot mirrors the ledger approximately: pending orders fill at the next
# candle's open (only when it is exactly one 15-minute step later), buys spend
# pct of equity less the 0.3% fee, sells of 100 close the position. Prices are
# pBTC integers; equity is tracked in pBTC floats, plenty for sizing decisions.
import json
import sys

STEP = 900000
FEE = 0.997
cash = 1e12
state = {}  # asset -> dict(hist, qty, entry, pending, last_close, last_t)
steps = 0
traded = False


def equity():
    return cash + sum(s["qty"] * s["last_close"] for s in state.values())


def decide(c):
    global cash, steps, traded
    asset, t = c["asset"], c["t"]
    o, close = float(c["open"]), float(c["close"])
    s = state.setdefault(asset, {"hist": [], "qty": 0.0, "entry": 0.0,
                                 "pending": None, "last_close": close, "last_t": 0})
    if asset == "ETH":
        steps += 1
    # Settle the order decided on this asset's previous line.
    p = s["pending"]
    if p and t == s["last_t"] + STEP:
        act, pct, eq = p
        if act == "buy":
            spend = eq * pct / 100
            if spend <= cash:
                qty = spend * FEE / o
                if s["qty"] > 0:
                    s["entry"] = (s["entry"] * s["qty"] + o * qty) / (s["qty"] + qty)
                else:
                    s["entry"] = o
                cash -= spend
                s["qty"] += qty
                traded = True
        elif s["qty"] > 0:
            cash += s["qty"] * o * FEE
            s["qty"] = 0.0
            s["entry"] = 0.0
            traded = True
    s["pending"] = None
    s["hist"].append(close)
    s["last_close"] = close
    s["last_t"] = t
    eq = equity()
    pos_frac = s["qty"] * close / eq if eq > 0 else 0.0
    hist = s["hist"]
    action = {"action": "hold"}
    if s["qty"] > 0 and close > s["entry"] * 1.05:
        action = {"action": "sell", "pct": 100}
    elif len(hist) >= 96 and close < max(hist[-96:]) * 0.96 and pos_frac < 0.5:
        action = {"action": "buy", "pct": 34}
    elif len(hist) >= 16 and close < max(hist[-16:]) * 0.98 and pos_frac < 0.85:
        action = {"action": "buy", "pct": 20}
    elif not traded and steps >= 240 and len(hist) >= 17:
        moms = {a: v["hist"][-1] / v["hist"][-17]
                for a, v in state.items() if len(v["hist"]) >= 17}
        if moms and max(moms, key=moms.get) == asset:
            action = {"action": "buy", "pct": 20}
    if action["action"] == "buy":
        # Reserve cash already promised to other assets' pending buys, so the
        # replay does not reject this order for insufficient BTC.
        reserved = sum(v["pending"][2] * v["pending"][1] / 100
                       for a, v in state.items()
                       if a != asset and v["pending"] and v["pending"][0] == "buy")
        afford = int((cash - reserved) / eq * 100) if eq > 0 else 0
        if afford < 20:
            action = {"action": "hold"}
        elif afford < action["pct"]:
            action["pct"] = afford
    if action["action"] != "hold":
        s["pending"] = (action["action"], action["pct"], eq)
    return action


def main():
    out = sys.stdout
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", errors="replace").strip()
        try:
            c = json.loads(line)
            ans = decide(c)
        except Exception:
            ans = {"action": "hold"}
        out.write(json.dumps(ans, separators=(",", ":")) + "\n")
        out.flush()


main()
