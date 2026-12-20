# Simulation Studio

Economy Lab compares a baseline economy, a profitable salvage patch and two ways to route a one-coin salvage fee. The headless Python engine supports two agents (A and B), one recipe and a shop with a finite wallet.

## Local setup on Windows

Use Python 3.11 or later. From the repository root in PowerShell, create the environment once.

```powershell
python -m venv .venv
```

When pytest is available in the environment, run the suite.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

For offline checks without pytest, run the import test and the fixture and engine tests.

```powershell
.\.venv\Scripts\python.exe tests\test_imports.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Keep the source bundle and reference documents local. See [current progress](docs/STATUS.md).

## Compare four scenarios

From the repository root in PowerShell, generate an offline report.

```powershell
.\.venv\Scripts\python.exe compare.py
```

Open the printed path to view the HTML report. The first run creates `reports/comparison/`. Later runs use numbered folders. Each folder also contains `metrics.csv` for per-cycle balances and `replay.json` for starting states, commands, events and final states.

The default run gives each scenario three attempts, or 12 ticks. A buys two ore, crafts a blade, salvages it and tries to sell the ore. B stays idle. Each scenario starts with nine coins per agent, 100 in the shop, zero in the treasury and unlimited source ore.

| Scenario | Ore per blade | Fee | Completed | A's net cash change | Shop at end | Treasury at end |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 2 | 0 | 1/3 | -2 | 102 | 0 |
| Patch | 3 | 0 | 3/3 | +3 | 97 | 0 |
| Treasury fee | 3 | 1 | 3/3 | 0 | 97 | 3 |
| Shop fee | 3 | 1 | 3/3 | 0 | 100 | 0 |

After the first baseline sale A has seven coins and cannot afford another eight-coin purchase. Both fees remove A's gain. The treasury fee drains one coin from the shop on each completed cycle. With the shop fee, the shop collects eight coins for ore and one for salvage before paying nine on resale. The report counts an attempt as complete only if all four actions succeed. Cash changes exclude remaining inventory.

At 101 attempts with unlimited ore, the patch and treasury fee both fail the last sale. The shop has only eight coins after the last purchase. The shop fee covers the ninth coin and all 101 sales succeed. This result applies to the scripted strategy and prices above.

To limit the initial stock or change the horizon, use the optional arguments below. An explicit output directory must be new.

```powershell
.\.venv\Scripts\python.exe compare.py --stock 2 --cycles 2 --out reports/limited
```

### Direct ore trading

Run `.\.venv\Scripts\python.exe compare.py --strategy trade` or call `compare(strategy="trade")`.
Each attempt takes two ticks (buy, sell). Compare the patch and shop fee within this route
to isolate the salvage fee. Both spend eight coins and recover six. A has seven left,
so the second purchase fails even with unlimited stock. The fee adds no cost here.
This checks direct resale only. The default salvage route takes four ticks per attempt.

Version 2 adds an optional `strategy` field in JSON and a matching CSV column.
Older reports use `salvage`. Replay continues to use the recorded commands.

### Blade affordability after salvage

Run `.\.venv\Scripts\python.exe compare.py --strategy mixed --cycles 1`.
After the requested salvage cycles, A buys ore, crafts once and waits one tick for delivery.
The completion count covers salvage cycles only. Final balances include the blade attempt.
With unlimited stock after one cycle, the patch leaves two coins and the shop fee leaves
one. Both deliver one blade. A rejected purchase can still lead to a craft from leftover ore.

Mixed reports use replay v3. The last ledger row per scenario has `phase=progression`
and is excluded from `attempts`. The other strategies retain v2.

### Minimum starting cash

Run `.\.venv\Scripts\python.exe compare.py --strategy mixed --cycles 1 --starting-cash 8`.
The option changes only A's opening coins (default 9) for any strategy. Mixed reports
also calculate the smallest balance that covers every action and the final blade delivery.
A separate run funds every purchase and fee up front. Its largest drop below opening
cash gives the minimum because prices and commands are fixed. A stock or shop liquidity
rejection on that run means no amount of starting cash can complete the route.

With unlimited ore, one salvage cycle and a final blade require 10 coins at baseline,
8 with the patch and 9 with either fee. At 8 coins the fee scenarios retain the first
blade after a rejected salvage. This does not count as completing the route.

Mixed v3 CSV and JSON ledger rows add optional scenario metrics `starting_cash`,
`minimum_cash`, `cash_blocker` and `route_completed`. A blocked minimum is blank in CSV
and null in JSON. Only the selected starting balance contributes to replay events.

Python callers can use `studio.economy.comparison.compare(cycles=3, stock=None, strategy="mixed", starting_cash=8)`. To reproduce an exported run, decode the JSON and call `run(World.restore(item["initial"]), bundle["commands_per_cycle"] * bundle["attempts"] + bundle.get("commands_after_cycles", []))` for each item in `bundle["runs"]`.

### Competing for the last ore

Run `.\.venv\Scripts\python.exe compare.py --strategy competition --cycles 1 --stock 4`.
A runs the same salvage cycles as in `mixed`. B waits with nine coins. Both then
request a purchase on the same tick, attempt to craft on the next tick and wait for
delivery. Only A's starting balance changes with `--starting-cash`.

Each scenario runs twice. Seed 42 resolves A's purchase first and seed 1000 resolves
B's first. These two cases cover both orders without estimating player odds. With
four ore and one successful salvage cycle, only one batch remains. Under the shop
fee at default balances the first buyer gets the blade. At baseline A has only seven
coins, so B gets the blade in either order. With six ore both can buy under the shop fee.

Competition uses replay v3 with eight runs. Each initial checkpoint supplies its seed.
The final command maps contain both actors. CSV and JSON ledger rows add `seed`,
`b_cash`, `b_ore`, `b_blades`, `buy_order`, `a_buy`, `b_buy`, `a_delivered` and
`b_delivered`. Purchase results and new blade counts describe only the final phase.
`completed` covers all commands in a row. `route_completed`, `minimum_cash` and
`cash_blocker` describe A alone under that order.

### Sharing the shop from the first cycle

Run `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 1 --stock 6`.
Both players buy, craft, salvage and sell in every cycle. They then try to buy,
craft and keep a blade. Each contested tick advances the scheduler. Seeds 42 and
1000 select different opening orders. Later orders can change or coincide.

With nine starting coins each and the shop fee, both players complete one salvage
cycle using four ore. Six starting ore leave one batch for the final purchase.
Eight let both players finish. In `competition`, B waits until the final purchase,
so six ore suffice for both. These are fixed scripts, not estimates of win rates.

Shared replay v3 uses both actors in `commands_per_cycle` and `commands_after_cycles`.
The CSV and JSON ledger record purchase order and results for every attempt.
`a_completed` and `b_completed` describe each player's actions in that row.
`completed` requires both. `route_completed` and `b_route_completed` include all
cycles and a newly delivered final blade for A and B respectively. `b_cash_change`
tracks B's contribution to the currency balance. The minimum still varies only A's cash.

### Compare a range of seeds

Run `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 1 --stock 6 --seeds 0 999`.
Both endpoints are included. Each scenario uses the same consecutive unsigned 32-bit seeds.
Python callers can pass `seed_range=(0, 999)` to `compare` with `strategy="shared"`.
Omitting the range keeps the original two seeds and detailed HTML.

Range reports use compact HTML and add `summary.csv` with counts for A only, B only,
both and neither. Each player's completion rate includes joint finishes. Per-cycle
metrics and v3 replays retain every run. Memory and file size grow with seeds and cycles.
Compare separate ranges before interpreting the split. Consecutive seeds can produce
different completion rates even at identical prices and stock.

### Sample the full seed range

Run `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 1 --stock 6 --sample-seeds 2000`
or pass `sample_size=2000` to `compare` with the shared strategy. Choose either
`--sample-seeds` or `--seeds`. For a sample of N, interval i starts at
`floor(i * 2**32 / N)` and ends before the next boundary. A separate Python
`Random(42)` draws one seed per interval. All scenarios reuse the same seeds.

Sampled replay v3 bundles add optional `sampling` metadata with the method, size
and sampler seed. Replay each recorded initial state directly. No resampling is needed.
The output describes one sample under the selected stock, cash and cycle settings.

### Compare completion across batches

Run `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 1 --stock 6 --sample-seeds 2000 --batches 10`.
Each batch uses a separate sampler seeded from 42 through 51. Each of the four scenarios
uses the same seeds within a batch. The first batch reproduces the original single sample.
Python callers can set `sampler_seed` when using `compare` with `sample_size`.

The top-level HTML compares each player's mean, minimum, maximum and sample standard
deviation across batches. The spread is in percentage points. `batches.csv` records
the counts for each scenario and sampler seed. Each subfolder retains the full v3
replays and metrics. Disk usage grows with batch count. The results describe these
settings and do not prove fairness for other strategies or conditions.

### Opening priority and later blade access

Shared seed sweeps and batch reports include `priority.csv`. First and second refer to
the resolver order of the first buy attempts, including rejected attempts. `a_first`
counts runs where A went first. `same_priority` counts runs where the same player
went first on both the opening and final purchases. `first_only`, `second_only`,
`both` and `neither` count new final blade deliveries. `first_finished` and
`second_finished` require the full route. The batch overview pools counts across batches.

Run `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 3 --stock 14 --sample-seeds 1000`.
For N cycles, use 4N + 2 ore to leave one final batch if both players buy every cycle.
Reuse the same sample size and sampler seed across horizons. These paired observations
measure association with opening order. They do not isolate a causal effect.

See the [Economy Lab findings and repeated shortage experiment](docs/ECONOMY_LAB.md).

## Compatibility

The comparison now returns four scenarios. The former Remedy row is named Treasury fee. Version 2 exports include a fee_recipient metric. World(fee=1) still pays the treasury. Use World(fee=1, fee_recipient="shop") to credit the shop on accepted salvage. Older checkpoints without feeRecipient restore with the treasury default.

## Engine contract

- `step(world, commands)` returns a new world and ordered events. Each tick accepts at most one operation per actor. Pass `{}` to advance without commands.
- `run(world, ticks)` applies a sequence of command maps. Events contain sequence number, tick, actor, operation and result.
- Due jobs complete before commands. Craft and salvage reserve the promised output for the following tick. A rejected command leaves the actor's resources untouched.
- `world.checkpoint()` returns a JSON-compatible snapshot including pending jobs, counters and scheduling state. Use `World.restore(snapshot)` to resume a trusted snapshot. Keep earlier events separately.
- Monetary values and quantities use nonnegative integers up to `2**53 - 1` for compatibility with the reference. The scheduler uses an unsigned 32-bit state.
