# Simulation Studio

Economy Lab compares a baseline economy, a profitable salvage patch and a one-coin fee remedy. The headless Python engine supports two agents (A and B), one recipe and a shop with a finite wallet.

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

## Compare three scenarios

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
| Remedy | 3 | 1 | 3/3 | 0 | 97 | 3 |

After the first baseline sale A has seven coins and cannot afford another eight-coin purchase. The fee removes A's gain but the shop still loses one coin per completed cycle. The report counts an attempt as complete only if all four actions succeed. Cash changes exclude remaining inventory.

To limit the initial stock or change the horizon, use the optional arguments below. An explicit output directory must be new.

```powershell
.\.venv\Scripts\python.exe compare.py --stock 2 --cycles 2 --out reports/limited
```

Python callers can use `studio.economy.comparison.compare(cycles=3, stock=None)`. To reproduce an exported run, decode the JSON and call `run(World.restore(item["initial"]), bundle["commands_per_cycle"] * bundle["attempts"])` for each item in `bundle["runs"]`.

## Engine contract

- `step(world, commands)` returns a new world and ordered events. Each tick accepts at most one operation per actor. Pass `{}` to advance without commands.
- `run(world, ticks)` applies a sequence of command maps. Events contain sequence number, tick, actor, operation and result.
- Due jobs complete before commands. Craft and salvage reserve the promised output for the following tick. A rejected command leaves the actor's resources untouched.
- `world.checkpoint()` returns a JSON-compatible snapshot including pending jobs, counters and scheduling state. Use `World.restore(snapshot)` to resume a trusted snapshot. Keep earlier events separately.
- Monetary values and quantities use nonnegative integers up to `2**53 - 1` for compatibility with the reference. The scheduler uses an unsigned 32-bit state.
