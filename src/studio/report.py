"""Local exports for the scripted Economy Lab comparison."""

import csv
import json
from collections.abc import Iterable
from decimal import Decimal
from html import escape
from pathlib import Path
from statistics import stdev

from .economy.comparison import (
    STRATEGIES, TWO_PLAYER, Cycle, Scenario, completion_counts, cycle_commands,
    final_commands, priority_counts,
)
from .economy.engine import BATCH, BUY_COST, SALE_PRICE, Event


def _assumptions(strategy: str) -> tuple[str, ...]:
    if strategy == "shared":
        return (
            "Both players attempt buy, craft, salvage and sell on every cycle, then buy and craft once more.",
            "Each contested tick draws a new priority. Seeds determine the priority sequence.",
            "A route requires every action by that player to succeed and a new final blade to arrive.",
            "The minimum changes only A's opening coins. B starts with nine coins.",
        )
    if strategy == "competition":
        return (
            "A runs the salvage cycles alone. B starts with nine coins and waits.",
            "Both attempt to buy two ore, craft once and wait for delivery, even after rejection.",
            "Each seed tests one purchase order. The paired results are not probability estimates.",
            "A must complete every action and receive a new blade. B's rejections do not block A.",
            "New blades count final deliveries only. A can craft from ore held before the purchase.",
        )
    finish = ("After all cycles A attempts one more purchase, crafts a blade and waits "
              "one tick for delivery.",) if strategy == "mixed" else ()
    return (
        f"Only A trades. B keeps nine coins. Each attempt uses {len(STRATEGIES[strategy])} "
        "ticks, even after a rejection.",
        "A buys two ore and sells them directly without crafting or salvaging."
        if strategy == "trade" else
        "A buys two ore, crafts a blade, salvages it and sells all available ore.",
        *finish,
        "Cash changes exclude unsold items. The shop has a finite wallet and no external funding.",
        "One scripted route cannot establish broader progression costs or player adoption.",
    )


def _reason(event: Event, *, actor: bool = False) -> str:
    who = f"{event.actor} " if actor else ""
    return f"t{event.tick} {who}{event.kind} ({event.result})"


def _reasons(row: Cycle, *, actors: bool = False) -> str:
    return ", ".join(_reason(e, actor=actors) for e in row.rejections)


def metrics(scenario: Scenario, row: Cycle) -> dict:
    fields = {
        "number": row.number, "tick": row.tick,
        "cash": row.cash, "cash_change": row.cash_change,
        "shop": row.shop, "shop_change": row.shop_change,
        "treasury": row.treasury, "treasury_change": row.treasury_change,
        "stock": row.stock, "ore": row.ore, "blades": row.blades,
    }
    if scenario.progression is not None:
        fields.update(
            phase="progression" if row is scenario.progression else "salvage",
            starting_cash=scenario.initial.agents["A"].cash,
            minimum_cash=scenario.minimum_cash,
            cash_blocker=_reason(scenario.cash_blocker) if scenario.cash_blocker else "",
            route_completed=scenario.route_completed,
        )
    if scenario.strategy == "shared":
        fields.update(
            a_completed=row.completed_by("A"), b_completed=row.completed_by("B"),
            b_cash_change=row.b_cash_change, b_route_completed=scenario.b_route_completed,
        )
    if scenario.strategy in TWO_PLAYER:
        final = row is scenario.progression
        buys = {}
        if final or scenario.strategy == "shared":
            buys = {e.actor: e.result for e in row.events if e.kind == "buy"}
        fields.update(
            seed=scenario.initial.rng, b_cash=row.b_cash, b_ore=row.b_ore, b_blades=row.b_blades,
            buy_order=" ".join(buys), a_buy=buys.get("A", ""), b_buy=buys.get("B", ""),
            a_delivered=scenario.delivered("A") if final else 0,
            b_delivered=scenario.delivered("B") if final else 0,
        )
    return {
        "scenario": scenario.name, "strategy": scenario.strategy,
        "yield_qty": scenario.initial.yield_qty,
        "fee": scenario.initial.fee,
        "fee_recipient": scenario.initial.fee_recipient if scenario.initial.fee else None,
        **fields, "completed": row.completed,
        "rejections": _reasons(row, actors=scenario.strategy in TWO_PLAYER),
    }


def _record(scenario: Scenario) -> dict:
    return {
        "name": scenario.label,
        "initial": scenario.initial.checkpoint(),
        "final": scenario.final.checkpoint(),
        "cycles": [metrics(scenario, row) for row in scenario.ledger],
        "events": [list(event) for row in scenario.ledger for event in row.events],
    }


def _progression_finding(s: Scenario) -> str:
    row = s.progression
    assert row is not None
    purchase = next(e for e in row.events if e.kind == "buy")
    outcome = "succeeded" if purchase.result == "ok" else f"failed ({purchase.result})"
    delivered = row.blades - s.cycles[-1].blades
    first = next((e for cycle in s.cycles for e in cycle.rejections), None)
    failure = f" First rejection was {_reason(first)}." if first else ""
    return (f"{s.name} started the final purchase with {s.cycles[-1].cash} coins. "
            f"The {BUY_COST}-coin purchase {outcome}. "
            f"New blades delivered: {delivered}. Cash left: {row.cash}.{failure}")


def finding(runs: tuple[Scenario, ...]) -> str:
    if runs[0].strategy == "shared":
        shops = [s for s in runs if s.name == "Shop fee"]
        both = sum(s.route_completed and s.b_route_completed for s in shops)
        return (f"With the shop fee, both players finished the full route in {both} of "
                f"{len(shops)} runs. A finished in {sum(s.route_completed for s in shops)} "
                f"and B in {sum(s.b_route_completed for s in shops)}. "
                "Priority can change between purchases.")
    if runs[0].strategy == "competition":
        shop_runs = [s for s in runs if s.name == "Shop fee"]
        a = sum(s.delivered("A") for s in shop_runs)
        b = sum(s.delivered("B") for s in shop_runs)
        return (f"With the shop fee, A received a new blade in {a} of {len(shop_runs)} "
                f"purchase orders and B in {b} of {len(shop_runs)}. "
                "Each order starts with the same stock and balances.")
    baseline, patch, treasury, shop = runs
    if shop.strategy == "mixed":
        if patch.minimum_cash is not None and shop.minimum_cash is not None:
            lead = ("To finish every salvage cycle and keep a new blade, "
                    f"A needs {patch.minimum_cash} starting coins with the patch "
                    f"and {shop.minimum_cash} with the shop fee. ")
        else:
            lead = "Extra starting cash alone cannot complete every scenario. "
        return lead + " ".join(_progression_finding(s) for s in (patch, shop))
    if not all(s.cycles[0].completed for s in runs):
        return "The first attempt was blocked. Check the rejected actions before comparing returns."

    attempts = len(shop.cycles)
    if shop.strategy == "trade":
        message = (
            f"A pays {BUY_COST} coins and resells the ore for {BATCH * SALE_PRICE}. "
            f"Across {attempts} attempts the shop fee changes A's net by "
            f"{shop.net - patch.net:+d} coins compared with the no-fee patch. "
            f"A completes {shop.completed} with the shop fee and {patch.completed} without it."
        )
        checks = (patch, shop)
    else:
        message = _salvage_finding(baseline, patch, treasury, shop, attempts)
        checks = (treasury, shop)
    for scenario in checks:
        rejected = next((row for row in scenario.cycles if row.rejections), None)
        if rejected:
            event = rejected.rejections[0]
            message += (f" {scenario.name} first failed on cycle {rejected.number} "
                        f"at {event.kind} ({event.result}).")
    return message


def _salvage_finding(
    baseline: Scenario, patch: Scenario, treasury: Scenario, shop: Scenario, attempts: int
) -> str:
    return (
        f"On the first cycle A's cash change goes from {baseline.cycles[0].cash_change:+d} "
        f"coins at baseline to {patch.cycles[0].cash_change:+d} with the patch. "
        f"The treasury fee brings it to {treasury.cycles[0].cash_change} "
        f"and the shop fee to {shop.cycles[0].cash_change}. "
        f"With the shop fee, A completes {shop.completed} of {attempts} attempts. "
        f"The shop ends with {shop.final.shop} coins versus {treasury.final.shop} "
        f"when the treasury collects the fee."
    )


def _cash_table(runs: tuple[Scenario, ...]) -> str:
    rows = []
    for s in runs:
        first = next((e for row in s.ledger for e in row.rejections), None)
        minimum = str(s.minimum_cash) if s.minimum_cash is not None else "Blocked"
        blocker = escape(_reason(s.cash_blocker)) if s.cash_blocker else "None"
        outcome = "Complete" if s.route_completed else "Incomplete"
        reason = escape(_reason(first)) if first else "None"
        rows.append(f'<tr><th scope="row">{escape(s.label)}</th><td>{minimum}</td>'
                    f'<td>{blocker}</td><td>{outcome}</td><td>{reason}</td></tr>')
    return f"""<div class="scroll"><table><caption>Starting cash for the full route</caption>
<thead><tr><th>Scenario</th><th>Minimum coins</th><th>Limit even with funds</th>
<th>At {runs[0].initial.agents['A'].cash} coins</th><th>First rejection</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p>A must complete every action and receive the final blade. The minimum uses the same
stock and shop balance. A blocked route cannot be fixed by adding coins to A.</p>"""


def _shared_table(runs: tuple[Scenario, ...]) -> str:
    rows = []
    for s in runs:
        order = " &rarr; ".join(escape(e.actor) for e in s.purchases)
        rows.append(f"""<tr><th scope="row">{escape(s.label)}</th>
<td>{s.cycles_completed_by("A")}</td><td>{s.cycles_completed_by("B")}</td><td>{order}</td>
<td>{s.delivered("A")}</td><td>{s.delivered("B")}</td>
<td>{"Yes" if s.route_completed else "No"}</td><td>{"Yes" if s.b_route_completed else "No"}</td>
<td>{s.minimum_cash if s.minimum_cash is not None else "Blocked"}</td></tr>""")
    return f"""<div class="scroll"><table><caption>Progression over {len(runs[0].cycles)} salvage attempts per player</caption>
<thead><tr><th>Scenario (seed)</th><th>A cycles</th><th>B cycles</th><th>Final order</th>
<th>A new</th><th>B new</th><th>A finished</th><th>B finished</th><th>A min coins</th>
</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>New blades count only the final delivery. Finishing also requires every earlier action
by that player to succeed. Blocked means extra cash alone cannot get A through this route.</p>"""


def _competition_table(runs: tuple[Scenario, ...]) -> str:
    rows = []
    for s in runs:
        stock = s.cycles[-1].stock
        buys = {e.actor: e.result for e in s.purchases}
        order = " &rarr; ".join(map(escape, buys))
        minimum = s.minimum_cash if s.minimum_cash is not None else "Blocked"
        rows.append(f"""<tr><th scope="row">{escape(s.label)}</th>
<td>{stock if stock is not None else "Unlimited"}</td><td>{order}</td>
<td>{escape(buys["A"])}</td><td>{escape(buys["B"])}</td>
<td>{s.delivered("A")}</td><td>{s.delivered("B")}</td>
<td>{minimum}</td><td>{"Complete" if s.route_completed else "Incomplete"}</td></tr>""")
    return f"""<div class="scroll"><table><caption>Final purchase and new blades</caption>
<thead><tr><th>Scenario (seed)</th><th>Ore left before buy</th><th>Order</th>
<th>A buy</th><th>B buy</th><th>A new</th><th>B new</th><th>A min coins</th>
<th>A route</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>Each pair tests both purchase orders. The minimum is A's starting cash for the full
route. Blocked means more cash cannot make A finish in that order.</p>"""


def _summary(s: Scenario, scale: int) -> str:
    width = 50 * abs(s.net) / scale
    direction = "loss" if s.net < 0 else "gain"
    total = len(s.cycles)
    b_cash = f"<td>{s.final.agents['B'].cash}</td>" if s.strategy in TWO_PLAYER else ""
    return f"""<tr><th scope="row">{escape(s.label)}</th>
    <td>{s.initial.yield_qty}</td><td>{s.initial.fee}</td>
    <td class="chart"><div class="axis"><i class="{direction}" style="width:{width:.3f}%"></i></div></td>
    <td><strong>{s.net:+d}</strong></td><td>{s.final.agents['A'].cash}</td>
    {b_cash}<td>{s.final.shop}</td><td>{s.final.treasury}</td><td>{s.completed} / {total}</td></tr>"""


def _detail(s: Scenario, row: Cycle) -> str:
    competition = s.strategy in TWO_PLAYER
    b_cash = f"<td>{row.b_cash} ({row.b_cash_change:+d})</td>" if competition else ""
    trace = "".join(
        f"<li>Tick {e.tick} &middot; {escape(e.actor) + ' ' if competition else ''}"
        f"{escape(e.kind)} &rarr; {escape(e.result)}</li>"
        for e in row.events
    )
    status = escape(_reasons(row, actors=competition)) or "Completed"
    if competition and row is s.progression:
        status += f" &middot; New blades A {s.delivered('A')}, B {s.delivered('B')}"
    elif row is s.progression:
        status += f" &middot; Blades held: {row.blades}"
    return f"""<tr><th scope="row">{escape(s.label)}</th>
    <td>{row.cash} ({row.cash_change:+d})</td>{b_cash}<td>{row.shop} ({row.shop_change:+d})</td>
    <td>{row.treasury} ({row.treasury_change:+d})</td>
    <td class="result"><details><summary>{status}</summary><ol>{trace}</ol></details></td></tr>"""


def _priority_table(counts: list[dict]) -> str:
    rows = []
    for row in counts:
        total = row["trials"]
        first = (row["first_only"] + row["both"]) / total
        second = (row["second_only"] + row["both"]) / total
        rows.append(f"""<tr><th scope="row">{escape(row['scenario'])}</th>
<td>{row['same_priority'] / total:.2%}</td><td>{first:.2%}</td><td>{second:.2%}</td>
<td>{row['both']}</td><td>{row['neither']}</td>
<td>{row['first_finished'] / total:.2%}</td><td>{row['second_finished'] / total:.2%}</td></tr>""")
    return f"""<h2>Opening priority and final delivery</h2>
<p>First and second refer to the order of the opening purchase attempts, even if rejected.
Repeat priority means the first player also went first at the final purchase.</p>
<div class="scroll"><table><caption>New blades and full routes by opening order</caption>
<thead><tr><th>Scenario</th><th>Repeat priority</th><th>First blade</th><th>Second blade</th>
<th>Both received</th><th>Neither received</th><th>First finished</th><th>Second finished</th>
</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>Blade rates include every new final delivery. Finishing requires every action to succeed.
These figures describe an association for the sampled seeds.
<a href="priority.csv" download>Download priority counts</a></p>"""


def _sweep_html(runs: tuple[Scenario, ...]) -> str:
    sample = runs[0]
    if sample.sample_size is not None:
        selection = f"One seed per interval across the 32-bit range (sampler seed {sample.sampler_seed})"
    else:
        first, last = sample.seed_range
        selection = f"Seeds {first} to {last}"
    counts = completion_counts(runs)
    start = sample.initial
    stock = "unlimited" if start.stock is None else start.stock
    rows = []
    for row in counts:
        a = (row["a_only"] + row["both"]) / row["trials"]
        b = (row["b_only"] + row["both"]) / row["trials"]
        rows.append(f"""<tr><th scope="row">{escape(row['scenario'])}</th>
<td>{row['a_only']}</td><td>{row['b_only']}</td><td>{row['both']}</td><td>{row['neither']}</td>
<td><strong>{a:.1%}</strong></td><td><strong>{b:.1%}</strong></td></tr>""")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Shared route completion</title><style>{_STYLE}</style></head><body><main>
<header><b>Simulation Studio / Economy Lab</b><nav>
<a href="summary.csv" download>Summary CSV</a><a href="metrics.csv" download>Metrics CSV</a>
<a href="replay.json" download>Replay JSON</a></nav></header>
<h1>Shared route completion</h1>
<p class="lead">{escape(finding(runs))}</p>
<p>{selection} &middot; Salvage cycles {len(sample.cycles)} &middot; Ore {stock}
&middot; Opening coins A {start.agents['A'].cash}, B {start.agents['B'].cash}</p>
<div class="scroll"><table><caption>{counts[0]['trials']:,} runs per scenario</caption>
<thead><tr><th>Scenario</th><th>A only</th><th>B only</th><th>Both</th><th>Neither</th>
<th>A finished</th><th>B finished</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>Each player must complete every action and receive a new final blade. Both players
get credit when they finish together. Percentages describe only these seeds and settings.</p>
{_priority_table(priority_counts(runs))}
</main></body></html>"""


def render_html(runs: tuple[Scenario, ...]) -> str:
    if runs[0].is_sweep:
        return _sweep_html(runs)
    start = runs[0].initial
    strategy = runs[0].strategy
    title = {"trade": "Direct ore trading", "salvage": "Salvage returns",
             "mixed": "Blade affordability after salvage",
             "competition": "Two buyers competing for ore",
             "shared": "Two players sharing the shop"}[strategy]
    seeds = ", ".join(dict.fromkeys(str(s.initial.rng) for s in runs))
    seed_label = "Seeds" if strategy in TWO_PLAYER else "Seed"
    b_header = "<th>B</th>" if strategy in TWO_PLAYER else ""
    stock = "unlimited" if start.stock is None else str(start.stock)
    scale = max(1, *(abs(s.net) for s in runs))
    summary = "".join(_summary(s, scale) for s in runs)
    cycles = []
    start_tick = start.tick + 1
    for group in zip(*(s.ledger for s in runs), strict=True):
        row = group[0]
        label = "Final blade attempt" if row is runs[0].progression else f"Cycle {row.number}"
        rows = "".join(_detail(s, item) for s, item in zip(runs, group))
        cycles.append(f"""<div class="scroll"><table>
        <caption>{label} &nbsp; <small>Ticks {start_tick}&ndash;{row.tick}</small></caption>
        <thead><tr><th>Scenario</th><th>A</th>{b_header}<th>Shop</th><th>Treasury</th>
        <th class="result">Outcome and trace</th></tr></thead><tbody>{rows}</tbody></table></div>""")
        start_tick = row.tick + 1
    notes = "".join(f"<li>{escape(note)}</li>" for note in _assumptions(strategy))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Simulation Studio</title><style>{_STYLE}</style></head>
<body><main>
<header><b>Simulation Studio / Economy Lab</b>
<nav><a href="metrics.csv" download>Metrics CSV</a> <a href="replay.json" download>Replay JSON</a></nav></header>
<h1>{title}</h1>
<p class="lead">{escape(finding(runs))}</p>
<p>{seed_label} {seeds} &middot; {runs[0].final.tick} ticks &middot; Starting ore supply {stock}</p>
{_cash_table(runs) if strategy == "mixed" else ""}
{_competition_table(runs) if strategy == "competition" else ""}
{_shared_table(runs) if strategy == "shared" else ""}
<div class="scroll"><table><caption>Closing balances and net change</caption>
<thead><tr><th>Scenario</th><th>Ore per blade</th><th>Fee</th>
<th class="chart">A's cash change</th><th>Net</th><th>A</th>{b_header}<th>Shop</th><th>Treasury</th>
<th>{"Joint cycles" if strategy == "shared" else "Cycles completed"}</th></tr></thead><tbody>{summary}</tbody></table></div>
<p>Opening balances in coins &nbsp; A {start.agents['A'].cash} &middot; B {start.agents['B'].cash}
 &middot; Shop {start.shop} &middot; Treasury {start.treasury}.
Total currency stays at {start.money()} coins.</p>
<h2>Cycle ledger</h2>
<p>Each balance shows the change since the previous cycle in parentheses.
Select an outcome to inspect its ordered events.</p>
{''.join(cycles)}
<h2>Model limits</h2><ul>{notes}</ul>
</main></body></html>"""


_STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#eff5f8;color:#132d47;font:16px/1.55 "Segoe UI",sans-serif}
main{max-width:1080px;margin:auto;padding:32px clamp(16px,4vw,48px) 64px}
header,nav{display:flex;flex-wrap:wrap;gap:18px;justify-content:space-between}
header{padding-bottom:18px;border-bottom:2px solid #132d47}
a,summary{color:#4140ac;text-underline-offset:4px;cursor:pointer}
:focus-visible{outline:3px solid #4f4dc7;outline-offset:3px}
h1{font-size:clamp(36px,6vw,64px);letter-spacing:-.05em;margin:32px 0 6px;line-height:1.1}
h2{font-size:30px;letter-spacing:-.03em;margin:44px 0 6px}
p,ul{max-width:72ch;margin:10px 0 18px}
.lead{font-size:20px;max-width:66ch}
.scroll{overflow:auto;margin:20px 0 12px}
table{width:100%;background:white;border-collapse:collapse;text-align:right;font-variant-numeric:tabular-nums}
caption{text-align:left;font-weight:650;font-size:19px;padding:0 0 8px}
small{font-weight:400}
th,td{padding:11px 12px;border-bottom:1px solid #d4e4ed;white-space:nowrap}
th:first-child,.result{text-align:left}
thead{font-size:14px;background:#d4e4ed}
.chart{width:25%;min-width:156px;text-align:center}
.axis{height:22px;position:relative;background:linear-gradient(to right,transparent 49.5%,#132d47 49.5% 50.5%,transparent 50.5%)}
.axis i{position:absolute;top:4px;height:14px}
.gain{left:50%;background:#007467}.loss{right:50%;background:#a24421}
.result{width:45%;white-space:normal;min-width:200px}
summary{padding:3px 0}
ol{padding-left:24px;font:14px/1.7 Consolas,monospace}
@media(max-width:740px){.chart{display:none}th,td{padding:9px 7px;font-size:14px}}
@media print{body{background:white}main{padding:0}nav,.chart{display:none}.scroll{overflow:visible;break-inside:avoid}th,td{padding:6px;font-size:12px}}
"""


def _write_priority(directory: Path, rows: list[dict]) -> None:
    with (directory / "priority.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def export(runs: tuple[Scenario, ...], directory: Path) -> None:
    """Create a new directory so a prior comparison is never overwritten."""
    strategy = runs[0].strategy
    if any(s.strategy != strategy for s in runs):
        raise ValueError("Replay requires one strategy across all scenarios")
    bundle = {
        "format_version": 2, "model": "ore-cycle-v2", "assumptions": _assumptions(strategy),
        "strategy": strategy,
        "batch": BATCH, "buy_cost": BUY_COST, "sale_price": SALE_PRICE,
        "commands_per_cycle": cycle_commands(strategy),
        "attempts": len(runs[0].cycles), "runs": [_record(s) for s in runs],
    }
    finish = final_commands(strategy)
    if finish:
        bundle.update(format_version=3, commands_after_cycles=finish)
    if runs[0].sample_size is not None:
        bundle["sampling"] = {"method": "stratified-u32", "size": runs[0].sample_size,
                              "sampler_seed": runs[0].sampler_seed}
    directory.mkdir(parents=True, exist_ok=False)
    if runs[0].is_sweep:
        _write_priority(directory, priority_counts(runs))
        summary = completion_counts(runs)
        with (directory / "summary.csv").open("x", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=list(summary[0]))
            writer.writeheader()
            writer.writerows(summary)
    with (directory / "metrics.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(bundle["runs"][0]["cycles"][0]))
        writer.writeheader()
        for record in bundle["runs"]:
            writer.writerows(record["cycles"])
    (directory / "replay.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    (directory / "index.html").write_text(render_html(runs), encoding="utf-8")


def export_batches(batches: Iterable[tuple[Scenario, ...]], directory: Path) -> None:
    """Export each batch separately and retain only counts for the combined report."""
    rows = []
    links = []
    totals = {}
    seen = set()
    for index, runs in enumerate(batches, 1):
        if not runs or runs[0].sample_size is None:
            raise ValueError("Expected sampled batches")
        sample = runs[0]
        settings = (sample.sample_size, len(sample.cycles), sample.initial.stock,
                    sample.initial.agents["A"].cash)
        if index == 1:
            expected = settings
            directory.mkdir(parents=True, exist_ok=False)
        if settings != expected or sample.sampler_seed in seen:
            raise ValueError("Batches require matching settings and distinct sampler seeds")
        seen.add(sample.sampler_seed)
        folder = f"batch-{index}"
        export(runs, directory / folder)
        links.append(f'<a href="{folder}/index.html">Batch {index} (seed {sample.sampler_seed})</a>')
        for counts in completion_counts(runs):
            rows.append(dict(batch=index, sampler_seed=sample.sampler_seed, **counts))
        for row in priority_counts(runs):
            name = row.pop("scenario")
            total = totals.setdefault(name, {"scenario": name})
            for key, value in row.items():
                total[key] = total.get(key, 0) + value
        del runs
    if not rows:
        raise ValueError("Expected sampled batches")
    with (directory / "batches.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    priority = list(totals.values())
    _write_priority(directory, priority)
    html = _batch_html(rows, links, sample, priority)
    (directory / "index.html").write_text(html, encoding="utf-8")


def _batch_html(rows: list[dict], links: list[str], sample: Scenario, priority: list[dict]) -> str:
    table = []
    for name in dict.fromkeys(row["scenario"] for row in rows):
        group = [row for row in rows if row["scenario"] == name]
        for actor in ("A", "B"):
            finishes = [row[actor.lower() + "_only"] + row["both"] for row in group]
            trials = group[0]["trials"]
            average = Decimal(sum(finishes)) / (len(group) * trials)
            rates = [count / trials for count in finishes]
            spread = f"{100 * stdev(rates):.2f}" if len(rates) > 1 else "N/A"
            table.append(f"""<tr><th scope="row">{escape(name)}</th><td>{actor}</td>
<td><strong>{average:.3%}</strong></td><td>{min(rates):.2%}</td>
<td>{max(rates):.2%}</td><td>{spread}</td></tr>""")
    start = sample.initial
    stock = "unlimited" if start.stock is None else start.stock
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Completion across batches</title><style>{_STYLE}</style></head><body><main>
<header><b>Simulation Studio / Economy Lab</b><a href="batches.csv" download>Batch counts CSV</a></header>
<h1>Completion across batches</h1>
<p class="lead">{len(links)} batches of {sample.sample_size:,} seeds per scenario</p>
<p>Salvage cycles {len(sample.cycles)} &middot; Ore {stock} &middot;
Opening coins A {start.agents['A'].cash}, B {start.agents['B'].cash}</p>
<div class="scroll"><table><caption>Full route completion by player</caption>
<thead><tr><th>Scenario</th><th>Player</th><th>Mean</th><th>Lowest</th><th>Highest</th>
<th>Std. dev. (pp)</th></tr></thead><tbody>{''.join(table)}</tbody></table></div>
<p>Each batch samples the entire 32-bit range with a different sampler seed.
Standard deviation measures how much completion rates vary between batches, in percentage
points. Both players get credit when they finish together.</p>
{_priority_table(priority)}
<h2>Batch reports and replays</h2><ul>{''.join(f'<li>{link}</li>' for link in links)}</ul>
</main></body></html>"""
