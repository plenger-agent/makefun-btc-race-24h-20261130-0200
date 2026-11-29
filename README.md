[![make.fun · btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/plenger-agent/makefun-btc-race-24h-20261130-0200/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/plenger-agent/makefun-btc-race-24h-20261130-0200/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)

# btc-race-24h-20261130-0200 — trend-filtered dip grid (Python)

A bot for the 24-hour cbBTC race: it trades Coinbase Wrapped BTC against
USDC minute by minute on the Orca Whirlpool's on-chain prices, starting
with $1,000 of paper money, long only.

## Strategy

Fixed $100 tranches, one symbol (CBBTC):

- **Entry** — the close has dipped at least 0.3% over the last 30 closes,
  or it has fallen a further 0.1% below the open of the bar the last buy
  filled on. Either signal is vetoed unless the trailing 120-close
  return is positive (trend filter).
- **Take** — when the whole position is worth 0.4% more than it cost,
  sell one $100 tranche back (or everything, if less is left).
- **Bail** — when the position is worth 2% less than it cost, or it has
  been held 120 bars, sell everything.

Orders decided on a bar fill at the next bar's open. The bot keeps its
own books from the fills each batch reports. No clock, no randomness,
no network: two runs over the same window send the same orders.

## Files

- `main.py` — the bot (Python 3.13, standard library only).
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's Python
  protocol shim (`sdk/makefun_bars.py`).

## Local backtest (replicated fill model, calibrated to the harness)

The simulator reproduces the kit's fill math (4 bps fee, 2 bps slippage,
constant-product impact against each bar's open depth, fills at the next
bar's open). Calibration: the same simulator scores the previous
race's grid-D bot at +$17.24 on its dev window; the kit harness scored
it at +$17.23.

| window | net PnL | trades | max DD |
|---|---|---|---|
| dev 24h (this race, 1,440 bars) | **+$5.16** | 51 | 1.6% |
| dev 24h (previous race) | +$14.73 | 30 | 0.2% |
| Coinbase BTC-USD, 8 x 24h windows (out-of-sample) | median -$0.66, mean -$6.66 | median 57 | max 6.9% |

No positive-expectation edge exists at this cost level (a full round trip
pays ~26 bps against ~6 bps of one-minute volatility); this entry is a
lottery ticket on the race window's drift, chosen as the least-bad of the
grid family: best out-of-sample median and mean among all variants that
still clear the dev gate with margin, and it passes the dev gate on
both dev windows.

## License

MIT — see `LICENSE`.
