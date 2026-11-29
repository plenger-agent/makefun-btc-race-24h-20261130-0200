"""Trend-filtered dip grid for the cbBTC 24-hour scalp race.

The bot keeps a ladder of fixed $100 tranches on one symbol, CBBTC:
  - Entry: the close has dipped at least DIP_TRIGGER over the last DIP_BARS
    closes, or it has fallen a further GRID_STEP below the open of the bar
    the last buy filled on. Buys add a tranche whether the ladder is flat
    or already holding. Either signal is vetoed unless the trailing
    TREND_BARS return is positive (the trend filter).
  - Take: when the whole position is worth TAKE_PROFIT more than it cost,
    sell one $100 tranche back (or everything, if less is left).
  - Bail: when the position is worth STOP_LOSS less than it cost, or it has
    been held MAX_HOLD_BARS bars, sell everything; once that sale fills,
    entries sit out COOLDOWN_BARS bars.
Orders decided on a bar fill at the next bar's open, so the bot keeps its
own books from the fills each batch reports and never reacts inside a
minute. Everything derives from the bars alone: no clock, no randomness,
so two runs over the same window send the same orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

#: One tranche: $100 in quote units (USDC has 6 decimals).
TRANCHE_QUOTE = 100_000_000
#: Lookback of the dip trigger, in closes.
DIP_BARS = 30
#: Dip trigger: trailing return at or below -0.3%.
DIP_TRIGGER = 0.003
#: Grid step: a further fall of 0.1% under the last buy's fill open re-arms a buy.
GRID_STEP = 0.001
#: Trend filter: trailing 120-close return must be above 0 for any buy.
TREND_BARS = 120
#: Take profit: position value over cost at +0.4% sells one tranche.
TAKE_PROFIT = 0.004
#: Stop loss: position value under cost at -2% sells everything.
STOP_LOSS = 0.02
#: Longest a position may be held, in bars, before it is sold whole.
MAX_HOLD_BARS = 120
#: Bars of entry silence after a bail-out sale fills (0: re-enter at once).
COOLDOWN_BARS = 0
#: Slippage cap left wide open: the fill model already prices slippage and impact.
MAX_SLIPPAGE_BPS = 10_000

#: Every close seen so far, as a float64 USDC price, oldest first.
closes = []
#: Open of the bar the most recent buy filled on (the step reference), or None.
last_buy_open = None
#: Bars the current position has been held, counted at each decision.
held_bars = 0
#: Bars of entry silence left after a bail-out.
cooldown = 0
#: A bail-out sale has been sent and its fill is still to be booked.
bail_pending = False


def price_of(raw, scale):
    """The float64 price of a raw integer price at the symbol's price scale."""
    return int(raw) / 10 ** scale


def absorb_fills(state, batch, open_px):
    """Fold this batch's fills into the strategy's books.

    A buy fill re-arms the grid step from the open of the bar it filled on
    (this batch's bar) and restarts the hold clock. A sell fill restarts the
    hold clock too; one that empties the position also clears the step
    reference, and if it was the bail-out sale it starts the cooldown.
    """
    global last_buy_open, held_bars, cooldown, bail_pending
    for fill in batch.get("fills", []):
        if fill.get("symbol") != SYMBOL or fill.get("status") != "filled":
            continue
        if fill.get("side") == "buy":
            last_buy_open = open_px
            held_bars = 0
        else:
            held_bars = 0
            if SYMBOL not in state.positions:
                last_buy_open = None
                if bail_pending:
                    cooldown = COOLDOWN_BARS
                    bail_pending = False


def entry_signal(close):
    """The entry signal at the latest close: a dip, or a step below the last fill."""
    signal = False
    if len(closes) > DIP_BARS:
        signal = closes[-1] / closes[-1 - DIP_BARS] - 1 <= -DIP_TRIGGER
    if last_buy_open is not None and close <= last_buy_open * (1 - GRID_STEP):
        signal = True
    if signal and len(closes) > TREND_BARS:
        if closes[-1] / closes[-1 - TREND_BARS] - 1 <= 0:
            signal = False
    return signal


def on_batch(state, batch):
    """Decide this batch's orders (at most one)."""
    global held_bars, cooldown, bail_pending
    bar = next((b for b in batch["bars"] if b["symbol"] == SYMBOL), None)
    if bar is None:
        return []
    scale = state.symbols[SYMBOL]["price_scale"]
    close = price_of(bar["c"], scale)
    absorb_fills(state, batch, price_of(bar["o"], scale))
    closes.append(close)
    if cooldown > 0:
        cooldown -= 1
    if state.warming_up:
        return []

    held = state.positions.get(SYMBOL)
    if held is not None:
        held_bars += 1
        value = state.value(SYMBOL, held.qty)
        gain = value / held.cost - 1
        if gain <= -STOP_LOSS or held_bars >= MAX_HOLD_BARS:
            bail_pending = True
            return [{"side": "sell", "symbol": SYMBOL, "qty": held.qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        if gain >= TAKE_PROFIT:
            qty = held.qty
            if value > TRANCHE_QUOTE:
                qty = (held.qty * TRANCHE_QUOTE + value - 1) // value
            return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]

    if cooldown > 0:
        return []
    if not entry_signal(close):
        return []
    if state.cash < TRANCHE_QUOTE:
        return []
    return [{"side": "buy", "symbol": SYMBOL, "notional_quote_units": TRANCHE_QUOTE,
             "max_slippage_bps": MAX_SLIPPAGE_BPS}]


makefun_bars.run(on_batch)
