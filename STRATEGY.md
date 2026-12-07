# Strategy: dip ladder with a recovery exit

The bot trades ETH, SOL and RAY against BTC on 15-minute candles. It only
buys weakness, in steps, and sells into strength:

- **Deep dip** — close more than 4% below the highest close of the last 96
  candles (24 hours): buy 34% of total holdings, while that asset's position
  is under half of equity.
- **Shallow dip** — close more than 2% below the highest close of the last
  16 candles (4 hours): buy 20%, while the position is under 85% of equity.
  Repeated shallow dips keep adding, so a falling market builds a position
  gradually instead of all at once.
- **Exit** — once the close is 5% above the average entry price, sell the
  whole position. No trailing stop: in backtests trailing stops and trend
  exits mostly sold the recovery early and paid extra 0.3% fees.
- **Safety trade** — if nothing has filled by step 240, buy 20% of the asset
  with the strongest 16-candle momentum, so the entry always has a trade.

Sizing is deliberately coarse because every order must be at least 20% of
total holdings. The bot mirrors the ledger approximately (pending orders
fill at the next candle's open, 0.3% fee) to know its cash, positions and
average entry prices. It is fully deterministic: no clock, no randomness.

The rule was chosen by backtesting on the practice window against EMA trend,
short momentum, cross-sectional rotation and other dip depths, then checking
the finalists under block-bootstrap resampling of the practice returns
(including sign-flipped blocks) to avoid a rule that only fits one uptrend.
