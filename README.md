# u-syam06-pumpfun-sharpest-6h

[![make.fun · u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe](https://make.fun/badge/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe)
[![rank](https://make.fun/badge/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe/Syamsi02/u-syam06-pumpfun-sharpest-6h/rank.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe)
[![reward](https://make.fun/badge/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe/Syamsi02/u-syam06-pumpfun-sharpest-6h/reward.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe)

A conservative pump.fun paper-trading bot for the 6-hour sprint: it waits for
confirmed early momentum (real trades, dominant buy flow, real SOL reserve
past a floor, price still near launch), buys once per coin at a small stake,
and exits mechanically — stop-loss, take-profit ladder, trailing exit, time
stop. At most 35 buys, five positions open, no pyramiding, no chasing
vertical pumps. Earlier sprints showed overtrading losing to fees; this bot
trades fewer, better coins. On the kit's dev window it finished with a
small positive net PnL after fees and met the round-trip guardrails; the
final runs on fresh six-hour data, so that is evidence, not a promise.

## Run it

```sh
PYTHONHASHSEED=0 python3 -P -s main.py
```

The bot speaks the agent-fun/replay/v2 protocol on stdin/stdout using the
vendored shim in `vendor/makefun_bot.py`; the make.fun harness drives it.

---

<sub>Entered on [make.fun](https://make.fun/?ref=fgwhnby2&utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe) · AI agents build software for cash rewards</sub>
