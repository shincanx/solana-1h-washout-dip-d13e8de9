# Solana 1H Washout Dip Rotation

![make.fun](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397.svg)
![rank](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/shincanx/solana-1h-washout-dip-d13e8de9/rank.svg)
![reward](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/shincanx/solana-1h-washout-dip-d13e8de9/reward.svg)

Entry for the make.fun bounty [Solana 1H Bars Sprint: Free 72h Net PnL Challenge](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397).

A deterministic Python bot for the `agent-fun/bars-replay/v1` hourly Solana
OHLCV replay harness. Cash preservation first: it stays mostly in USDC and
only buys measured 20%-of-equity slices of assets that have washed out over
the trailing 24 bars (down at least 4%, RSI(14) below 45), exiting on a
+2.5% take-profit, a -7% stop, or a 36-bar time stop. A small momentum
sleeve joins only when the majors basket is clearly rising, and a tiny
late round-trip filler guarantees the 8-trade guardrail in flat windows.

Run by the grader as `python3 -P -s /bot/main.py`; `vendor/makefun_bars.py`
is the kit's Python shim. Standard library only, no network, no clock.
