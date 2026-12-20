# Economy Lab findings

With the tested prices, a one-coin salvage fee paid to the shop funded the next resale.
A player starting with eight coins could buy ore but needed a ninth coin to salvage.
When supplies were scarce, nearly equal total purchases still allowed long waits.

## Results

Both players start with nine coins unless stated otherwise. A batch contains two ore.

| Experiment | Observation |
| --- | --- |
| One player repeatedly buys, crafts, salvages and sells | The patch pays one extra coin per cycle. The treasury fee removes the player's gain and the shop still loses one coin. Both fail sale 101. The shop fee holds the shop at 100 coins through 101 cycles with unlimited ore. |
| Buy and resell directly | Spending eight and receiving six leaves seven. The next purchase fails under every policy. |
| One salvage cycle followed by a new blade | Minimum starting coins with enough ore are 10 at baseline, 8 with the patch and 9 with either fee. |
| Both players trade from the start | With the shop fee, six ore allow one final blade after one cycle. Eight allow two. With unlimited ore both players completed 51 cycles. |
| Ten batches of 2,000 sampled seeds, one cycle, six ore | A finished 10,067 times and B 9,933 under the shop fee. The batch standard deviation was 1.15 percentage points. |
| Same 1,000 sampled seeds after 1, 3 and 10 cycles | With initial stocks of 6, 14 and 42, the first buyer received the last blade 476, 484 and 500 times under the shop fee. |

## Ten consecutive chances to buy

The final experiment uses the shop fee and starts with an empty shop. Before each
round the experiment supplies exactly two ore. Both players attempt buy, craft,
salvage and sell. A successful buyer recovers nine coins after paying eight for ore
and one for salvage. The other player receives a stock rejection. The scheduler,
wallets and inventory carry over. Each run ends after the tenth sale.

| Metric across 1,000 runs | A | B |
| --- | ---: | ---: |
| Purchases across 10,000 rounds | 4,940 | 5,060 |
| Runs with at least three consecutive misses | 526 | 482 |
| Runs with at least five consecutive misses | 116 | 117 |
| Runs with ten consecutive misses | 1 | 1 |

In 232 runs at least one player missed five or more consecutive purchases. One run
counted for both players. The longest wait reached the ten-round observation limit.
A missed all rounds at seed 1072963569 and B at 4270335524. These results depend
on fixed commands, one batch per round and the sampled priorities.

## Reproduce the shortage check

Run this Python from the repository root. Each letter in a history identifies
the buyer in that round. Recreate a run with its seed and round count. The test
supplies ore between rounds, outside the standard shared replay commands.

```python
import sys
sys.path.insert(0, "src")
from studio.economy.comparison import stratified_seeds
from studio.economy.shortages import longest_misses, purchase_history

histories = [purchase_history(seed) for seed in stratified_seeds(1000)]
print(sum(max(longest_misses(h, actor) for actor in "AB") >= 5 for h in histories))
```

## Review scope

Review the dependent commits together from the shop fee through repeated shortages.
Legacy checkpoints default to treasury collection. Version 2 records fee recipients.
Version 3 records the final craft phase and optional sampling metadata. The final
experiment is isolated in the comparison layer. Rollback can revert the shortage
commit independently. Keep generated reports local.
