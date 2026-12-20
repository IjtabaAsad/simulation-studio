"""Exercise comparison metrics and round-trip exported scenarios offline."""

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from studio.economy import World, run
from studio.economy.comparison import compare, completion_counts, priority_counts
from studio.report import export, export_batches, finding, render_html


class ComparisonTests(unittest.TestCase):
    def test_same_horizon_and_currency_conservation(self):
        runs = compare()
        self.assertEqual([s.final.tick for s in runs], [12, 12, 12, 12])
        self.assertEqual([s.net for s in runs], [-2, 3, 0, 0])
        self.assertEqual([s.completed for s in runs], [1, 3, 3, 3])
        self.assertEqual([s.final.shop for s in runs], [102, 97, 97, 100])
        self.assertEqual([s.final.treasury for s in runs], [0, 0, 3, 0])
        for s in runs:
            self.assertEqual(sum(row.cash_change for row in s.cycles), s.net)
            for row in s.cycles:
                self.assertEqual(row.cash_change + row.shop_change + row.treasury_change, 0)
                self.assertEqual(row.cash + row.shop + row.treasury + 9, 118)
        self.assertEqual(runs[0].cycles[1].rejections[0].result, "cash")

    def test_stock_exhaustion_and_blocked_start(self):
        patch = compare(2, stock=2)[1]
        self.assertEqual(patch.completed, 1)
        self.assertEqual(patch.cycles[1].stock, 0)
        self.assertEqual(patch.cycles[1].rejections[0].result, "stock")
        blocked = compare(1, stock=0)
        self.assertTrue(all(s.completed == s.net == 0 for s in blocked))
        self.assertIn("blocked", finding(blocked))
        self.assertIn("buy (stock)", render_html(blocked))

    def test_unpaid_sale_is_not_a_completed_cycle(self):
        _, patch, treasury, shop = compare(101)
        last = patch.cycles[-1]
        self.assertEqual(patch.completed, 100)
        self.assertEqual(last.rejections[0].result, "liquidity")
        self.assertEqual((last.ore, last.cash_change), (3, -8))

        self.assertEqual(treasury.completed, 100)
        self.assertEqual(treasury.cycles[99].shop, 0)
        self.assertEqual(treasury.cycles[100].rejections[0].result, "liquidity")
        self.assertEqual(shop.completed, 101)
        for row in shop.cycles:
            self.assertEqual((row.cash, row.shop, row.treasury), (9, 100, 0))
            self.assertEqual((row.ore, row.blades), (0, 0))

    def test_finite_supply_still_limits_shop_fee(self):
        runs = compare(3, stock=2)
        shop = runs[-1]
        self.assertEqual(shop.completed, 1)
        self.assertEqual(shop.cycles[1].rejections[0].result, "stock")
        self.assertEqual(shop.final.shop, 100)
        self.assertIn("Shop fee first failed on cycle 2", finding(runs))

    def test_direct_trade_cost_and_rejections(self):
        runs = compare(strategy="trade")
        for scenario in runs:
            self.assertEqual((scenario.net, scenario.completed, scenario.final.tick), (-2, 1, 6))
            self.assertEqual((scenario.final.shop, scenario.final.treasury), (102, 0))
            self.assertEqual(scenario.cycles, runs[0].cycles)
            self.assertEqual(scenario.cycles[1].rejections[0].result, "cash")
        self.assertIn("net by +0 coins", finding(runs))
        limited = compare(2, strategy="trade", stock=2)
        self.assertIn("Shop fee first failed on cycle 2 at buy (stock)", finding(limited))
        self.assertIn("blocked", finding(compare(strategy="trade", stock=0)))
        with self.assertRaises(ValueError):
            compare(strategy="unknown")

    def test_direct_trade_exports(self):
        runs = compare(strategy="trade")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "trade"
            with self.assertRaises(ValueError):
                export((*runs[:3], compare()[-1]), target)
            export(runs, target)
            bundle = json.loads((target / "replay.json").read_text(encoding="utf-8"))
            self.assertEqual(bundle["strategy"], "trade")
            self.assertEqual(bundle["commands_per_cycle"], [{"A": "buy"}, {"A": "sell"}])
            for item in bundle["runs"]:
                end, events = run(World.restore(item["initial"]),
                                  bundle["commands_per_cycle"] * bundle["attempts"])
                self.assertEqual(end.checkpoint(), item["final"])
                self.assertEqual([list(e) for e in events], item["events"])
            with (target / "metrics.csv").open(encoding="utf-8", newline="") as f:
                self.assertEqual({row["strategy"] for row in csv.DictReader(f)}, {"trade"})
            html = (target / "index.html").read_text(encoding="utf-8")
            self.assertIn("Direct ore trading", html)
            self.assertIn("Ticks 3&ndash;4", html)

    def test_mixed_blade_affordability_and_delivery(self):
        runs = compare(1, strategy="mixed")
        self.assertEqual([s.cycles[-1].cash for s in runs], [7, 10, 9, 9])
        self.assertEqual([s.progression.cash for s in runs], [7, 2, 1, 1])
        self.assertEqual([s.progression.blades for s in runs], [0, 1, 1, 1])
        self.assertEqual(runs[0].progression.rejections[0].result, "cash")
        for s in runs:
            self.assertEqual(s.completed, 1)
            self.assertEqual(s.final.tick, 7)
            self.assertIsNone(s.final.agents["A"].job)
            self.assertEqual(s.final.money(), s.initial.money())
        self.assertEqual(runs[-1].progression.events[-1].result, "blade+1")
        self.assertIn("Shop fee started the final purchase with 9 coins", finding(runs))

    def test_mixed_stock_and_leftover_ore(self):
        limited = compare(1, stock=2, strategy="mixed")
        self.assertIn("failed (stock)", finding(limited))
        self.assertEqual(limited[-1].progression.blades, 0)
        runs = compare(101, strategy="mixed")
        patch = runs[1]
        self.assertEqual(patch.cycles[-1].ore, 3)
        self.assertEqual(patch.progression.rejections[0].result, "capacity")
        self.assertEqual((patch.progression.blades, patch.progression.ore), (1, 1))
        self.assertIn("failed (capacity). New blades delivered: 1", finding(runs))
        self.assertTrue(runs[-1].progression.completed)

    def test_mixed_export_replays_final_delivery_once(self):
        runs = compare(3, strategy="mixed")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "mixed"
            export(runs, target)
            bundle = json.loads((target / "replay.json").read_text(encoding="utf-8"))
            self.assertEqual(bundle["format_version"], 3)
            commands = bundle["commands_per_cycle"] * bundle["attempts"]
            commands += bundle["commands_after_cycles"]
            self.assertEqual(len(commands), 15)
            self.assertEqual(commands[-1], {})
            for item in bundle["runs"]:
                end, events = run(World.restore(item["initial"]), commands)
                self.assertEqual(end.checkpoint(), item["final"])
                self.assertEqual([list(e) for e in events], item["events"])
            with (target / "metrics.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([r["phase"] for r in rows], (["salvage"] * 3 + ["progression"]) * 4)
            self.assertIn("Final blade attempt &nbsp; <small>Ticks 13&ndash;15", render_html(runs))

    def test_mixed_cash_minimum_is_tight(self):
        for count, expected in ((1, [10, 8, 9, 9]), (3, [14, 8, 9, 9])):
            runs = compare(count, strategy="mixed", starting_cash=0)
            self.assertEqual([s.minimum_cash for s in runs], expected)
            self.assertTrue(all(not s.route_completed for s in runs))
            for index, minimum in enumerate(expected):
                with self.subTest(cycles=count, scenario=runs[index].name):
                    at = compare(count, strategy="mixed", starting_cash=minimum)[index]
                    below = compare(count, strategy="mixed", starting_cash=minimum - 1)[index]
                    self.assertTrue(at.route_completed)
                    self.assertEqual(at.final.agents["A"].blade, 1)
                    self.assertFalse(below.route_completed)
                    self.assertEqual(at.initial.agents["B"].cash, 9)
                    self.assertEqual(at.initial.money(), at.final.money())
                    self.assertEqual(at.minimum_cash, below.minimum_cash)

    def test_rejected_salvage_leaves_a_blade_but_fails_route(self):
        runs = compare(1, strategy="mixed", starting_cash=8)
        shop = runs[-1]
        self.assertEqual(shop.cycles[0].rejections[0].result, "cash")
        self.assertEqual(shop.final.agents["A"].blade, 1)
        self.assertFalse(shop.route_completed)
        self.assertTrue(runs[1].route_completed)
        self.assertIn("t3 salvage (cash)", finding(runs))
        self.assertIn("At 8 coins", render_html(runs))

    def test_more_cash_cannot_fix_stock_or_shop_liquidity(self):
        limited = compare(1, strategy="mixed", stock=3, starting_cash=0)
        for s in limited:
            self.assertIsNone(s.minimum_cash)
            self.assertEqual((s.cash_blocker.tick, s.cash_blocker.result), (5, "stock"))
        self.assertIn("t5 buy (stock)", render_html(limited))
        exact = compare(1, strategy="mixed", stock=4)
        self.assertEqual([s.minimum_cash for s in exact], [10, 8, 9, 9])
        baseline, patch, treasury, shop = compare(101, strategy="mixed", starting_cash=210)
        self.assertEqual(baseline.minimum_cash, 210)
        self.assertTrue(baseline.route_completed)
        for s in (patch, treasury):
            self.assertIsNone(s.minimum_cash)
            self.assertEqual((s.cash_blocker.tick, s.cash_blocker.result), (404, "liquidity"))
            self.assertFalse(s.route_completed)
        self.assertEqual(shop.minimum_cash, 9)
        self.assertTrue(shop.route_completed)

    def test_custom_cash_replay_and_metrics(self):
        runs = compare(1, strategy="mixed", starting_cash=8)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "cash"
            export(runs, target)
            with (target / "metrics.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[-1]["starting_cash"], "8")
            self.assertEqual(rows[-1]["minimum_cash"], "9")
            self.assertEqual(rows[-1]["route_completed"], "False")
            bundle = json.loads((target / "replay.json").read_text(encoding="utf-8"))
            item = bundle["runs"][-1]
            start = World.restore(item["initial"])
            self.assertEqual(start.agents["A"].cash, 8)
            end, events = run(start, bundle["commands_per_cycle"] + bundle["commands_after_cycles"])
            self.assertEqual(end.checkpoint(), item["final"])
            self.assertEqual([list(e) for e in events], item["events"])

    def test_starting_cash_validation(self):
        for value in (-1, True, 0.5, 2**53):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compare(strategy="mixed", starting_cash=value)
        for strategy in ("trade", "salvage"):
            runs = compare(1, strategy=strategy, starting_cash=7)
            self.assertTrue(all(s.initial.agents["A"].cash == 7 for s in runs))
            self.assertTrue(all(s.completed == 0 for s in runs))

    def test_competition_isolates_the_last_purchase(self):
        solo = compare(1, stock=4, strategy="mixed")
        runs = compare(1, stock=4, strategy="competition")
        self.assertEqual(len(runs), 8)
        for control, first, second in zip(solo, runs[::2], runs[1::2], strict=True):
            self.assertEqual(control.cycles, first.cycles)
            self.assertEqual(control.cycles, second.cycles)
            self.assertEqual([e.actor for e in first.purchases], ["A", "B"])
            self.assertEqual([e.actor for e in second.purchases], ["B", "A"])
            self.assertEqual(first.minimum_cash, control.minimum_cash)
            self.assertIsNone(second.minimum_cash)
            self.assertEqual((second.cash_blocker.actor, second.cash_blocker.result), ("A", "stock"))
            self.assertFalse(second.route_completed)
            self.assertEqual((second.delivered("A"), second.delivered("B")), (0, 1))
        self.assertEqual(runs[0].purchases[0].result, "cash")
        self.assertEqual(runs[0].delivered("B"), 1)
        for first in runs[2::2]:
            self.assertTrue(first.route_completed)
            self.assertFalse(first.progression.completed)
            self.assertEqual((first.delivered("A"), first.delivered("B")), (1, 0))
        for s in runs:
            self.assertEqual(s.final.money(), s.initial.money())
            self.assertEqual((s.final.tick, s.final.stock), (7, 0))

    def test_competition_supply_and_leftover_blade(self):
        for stock, expected in ((2, (0, 0)), (3, (0, 0)), (6, (1, 1)), (None, (1, 1))):
            for shop in compare(1, stock=stock, strategy="competition")[-2:]:
                self.assertEqual((shop.delivered("A"), shop.delivered("B")), expected)
                self.assertEqual(shop.route_completed, bool(expected[0]))
        for shop in compare(1, stock=4, strategy="competition", starting_cash=8)[-2:]:
            self.assertEqual(shop.final.agents["A"].blade, 1)
            self.assertEqual((shop.delivered("A"), shop.delivered("B")), (0, 1))
            self.assertFalse(shop.route_completed)

    def test_competition_replay_and_actor_metrics(self):
        runs = compare(3, stock=8, strategy="competition")
        self.assertEqual(runs, compare(3, stock=8, strategy="competition"))
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "competition"
            export(runs, target)
            bundle = json.loads((target / "replay.json").read_text(encoding="utf-8"))
            self.assertEqual(bundle["format_version"], 3)
            self.assertEqual(bundle["commands_after_cycles"],
                             [{"A": "buy", "B": "buy"}, {"A": "craft", "B": "craft"}, {}])
            commands = bundle["commands_per_cycle"] * bundle["attempts"] + bundle["commands_after_cycles"]
            for item, s in zip(bundle["runs"], runs, strict=True):
                end, events = run(World.restore(item["initial"]), commands)
                self.assertEqual(item["name"], s.label)
                self.assertEqual(end.checkpoint(), item["final"])
                self.assertEqual([list(e) for e in events], item["events"])
            with (target / "metrics.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 32)
            self.assertEqual(rows[-2]["b_cash"], "9")
            self.assertEqual(rows[-1]["b_cash"], "1")
            self.assertEqual(rows[-1]["buy_order"], "B A")
            self.assertEqual(rows[-1]["b_delivered"], "1")
            self.assertIn("t13 A buy (stock)", rows[-1]["rejections"])
            html = (target / "index.html").read_text(encoding="utf-8")
            self.assertIn("B buy (stock)", html)
            self.assertNotIn("Only A trades", html)
            self.assertIn("1 of 2 purchase orders", html)

    def test_shared_consumes_two_batches_per_cycle(self):
        late = compare(1, strategy="competition", stock=6)
        shared = compare(1, strategy="shared", stock=6)
        for control, s in zip(late[-2:], shared[-2:], strict=True):
            self.assertEqual(control.cycles[0].stock, 4)
            self.assertEqual((control.delivered("A"), control.delivered("B")), (1, 1))
            self.assertEqual(s.cycles[0].stock, 2)
            self.assertEqual((s.cycles[0].cash, s.cycles[0].b_cash, s.cycles[0].shop), (9, 9, 100))
            self.assertEqual(s.completed, 1)
            self.assertNotEqual(s.route_completed, s.b_route_completed)
            self.assertEqual(s.delivered("A") + s.delivered("B"), 1)
        self.assertTrue(shared[-2].route_completed)
        self.assertTrue(shared[-1].b_route_completed)
        for s in compare(1, strategy="shared", stock=8)[-2:]:
            self.assertTrue(s.route_completed and s.b_route_completed)
            self.assertEqual((s.minimum_cash, s.final.stock), (9, 0))

    def test_shared_counts_each_actor_and_tracks_changing_priority(self):
        for s in compare(2, strategy="shared", stock=6)[-2:]:
            self.assertEqual(s.completed, 1)
            counts = [s.cycles_completed_by(actor) for actor in ("A", "B")]
            self.assertEqual(sorted(counts), [1, 2])
            self.assertFalse(s.route_completed or s.b_route_completed)
        for s in compare(2, strategy="shared", stock=10)[-2:]:
            first = s.cycles[0].events[0].actor
            self.assertNotEqual(first, s.purchases[0].actor)
            self.assertEqual(s.delivered(first), 0)
            self.assertEqual(s.delivered(s.purchases[0].actor), 1)

    def test_shared_rejections_do_not_credit_a_retained_blade(self):
        for s in compare(1, strategy="shared", stock=8, starting_cash=8)[-2:]:
            self.assertEqual((s.cycles_completed_by("A"), s.cycles_completed_by("B")), (0, 1))
            self.assertEqual(s.final.agents["A"].blade, 1)
            self.assertEqual(s.delivered("A"), 0)
            self.assertFalse(s.route_completed)
            self.assertTrue(s.b_route_completed)
            self.assertEqual(s.minimum_cash, 9)

    def test_shared_shop_liquidity_at_cycle_51(self):
        runs = compare(51, strategy="shared")
        for s in runs[2:6]:
            self.assertEqual(s.cycles[49].shop, 0)
            self.assertEqual(s.completed, 50)
            self.assertEqual(len(s.cycles[50].rejections), 1)
            self.assertEqual(s.cycles[50].rejections[0].result, "liquidity")
            self.assertEqual(s.cycles_completed_by("A") + s.cycles_completed_by("B"), 101)
        for s in runs[-2:]:
            self.assertTrue(s.route_completed and s.b_route_completed)
            self.assertTrue(all(row.shop == 100 for row in s.cycles))
        for s in runs:
            for row in s.ledger:
                self.assertEqual(row.cash_change + row.b_cash_change + row.shop_change
                                 + row.treasury_change, 0)

    def test_shared_export_and_replay(self):
        runs = compare(2, strategy="shared", stock=6)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "shared"
            export(runs, target)
            bundle = json.loads((target / "replay.json").read_text(encoding="utf-8"))
            self.assertEqual(bundle["format_version"], 3)
            self.assertEqual(bundle["commands_per_cycle"],
                             [{"A": op, "B": op} for op in ("buy", "craft", "salvage", "sell")])
            commands = bundle["commands_per_cycle"] * bundle["attempts"] + bundle["commands_after_cycles"]
            for item in bundle["runs"]:
                end, events = run(World.restore(item["initial"]), commands)
                self.assertEqual(end.checkpoint(), item["final"])
                self.assertEqual([list(e) for e in events], item["events"])
            with (target / "metrics.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 24)
            self.assertEqual(rows[-3]["buy_order"], "B A")
            self.assertEqual(rows[-2]["a_completed"], "False")
            self.assertEqual(rows[-2]["b_completed"], "True")
            self.assertEqual(rows[0]["b_cash_change"], "-2")
            html = (target / "index.html").read_text(encoding="utf-8")
            self.assertIn("Joint cycles", html)
            self.assertIn("B cycles", html)
            self.assertNotIn("B starts with nine coins and waits", html)

    def test_shared_seed_range_and_outcomes(self):
        def sweep(stock):
            return compare(1, strategy="shared", stock=stock, seed_range=(40, 49))

        runs = sweep(6)
        self.assertEqual(runs, sweep(6))
        self.assertEqual([s.initial.rng for s in runs], list(range(40, 50)) * 4)
        counts = completion_counts(runs)
        self.assertEqual(counts[0]["neither"], 10)
        for row in counts[1:]:
            self.assertEqual(row["a_only"] + row["b_only"], 10)
            self.assertEqual(row["both"] + row["neither"], 0)
        self.assertEqual(completion_counts(sweep(8))[-1]["both"], 10)
        self.assertEqual(completion_counts(sweep(4))[-1]["neither"], 10)
        self.assertEqual([s.initial.rng for s in compare(1, strategy="shared")][-2:], [42, 1000])

    def test_seed_range_bounds_and_strategy(self):
        for endpoints in ((-1, 5), (2, 1), (0, 2**32), (False, 1), (1, 1.5)):
            with self.subTest(endpoints=endpoints), self.assertRaises(ValueError):
                compare(strategy="shared", seed_range=endpoints)
        with self.assertRaises(ValueError):
            compare(strategy="competition", seed_range=(1, 2))
        top = 2**32 - 1
        self.assertEqual(len(compare(strategy="shared", seed_range=(top, top))), 4)

    def test_shared_sweep_report_and_replays(self):
        runs = compare(1, strategy="shared", stock=6, seed_range=(0, 9))
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sweep"
            export(runs, target)
            with (target / "summary.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[-1]["trials"], "10")
            self.assertEqual(int(rows[-1]["a_only"]), sum(s.route_completed for s in runs[-10:]))
            html = (target / "index.html").read_text(encoding="utf-8")
            self.assertIn("Seeds 0 to 9", html)
            self.assertIn("summary.csv", html)
            self.assertNotIn("<details>", html)
            bundle = json.loads((target / "replay.json").read_text(encoding="utf-8"))
            self.assertEqual(bundle["format_version"], 3)
            self.assertEqual(len(bundle["runs"]), 40)
            for item in bundle["runs"]:
                end, events = run(World.restore(item["initial"]),
                                  bundle["commands_per_cycle"] + bundle["commands_after_cycles"])
                self.assertEqual(end.checkpoint(), item["final"])
                self.assertEqual([list(e) for e in events], item["events"])

    def test_stratified_shared_seeds_cover_the_domain(self):
        size = 17
        runs = compare(1, strategy="shared", stock=6, sample_size=size)
        self.assertEqual(runs, compare(1, strategy="shared", stock=6, sample_size=size))
        seeds = [s.initial.rng for s in runs[:size]]
        self.assertEqual([s.initial.rng for s in runs], seeds * 4)
        for i, seed in enumerate(seeds):
            self.assertLessEqual(i * 2**32 // size, seed)
            self.assertLess(seed, (i + 1) * 2**32 // size)
        for row in completion_counts(runs)[1:]:
            self.assertEqual(row["a_only"] + row["b_only"], size)
        self.assertEqual(len(compare(1, strategy="shared", sample_size=1)), 4)

    def test_stratified_seed_validation(self):
        for size in (0, -1, True, 2.5, 2**32 + 1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                compare(strategy="shared", sample_size=size)
        with self.assertRaises(ValueError):
            compare(strategy="shared", sample_size=2, seed_range=(1, 2))
        with self.assertRaises(ValueError):
            compare(strategy="competition", sample_size=2)

    def test_stratified_report_replays_recorded_seeds(self):
        runs = compare(1, strategy="shared", stock=6, sample_size=5)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sample"
            export(runs, target)
            bundle = json.loads((target / "replay.json").read_text(encoding="utf-8"))
            self.assertEqual(bundle["sampling"], {
                "method": "stratified-u32", "size": 5, "sampler_seed": 42,
            })
            self.assertEqual(bundle["format_version"], 3)
            for item, scenario in zip(bundle["runs"], runs, strict=True):
                self.assertEqual(item["initial"]["rng"], scenario.initial.rng)
                end, events = run(World.restore(item["initial"]),
                                  bundle["commands_per_cycle"] + bundle["commands_after_cycles"])
                self.assertEqual(end.checkpoint(), item["final"])
                self.assertEqual([list(e) for e in events], item["events"])
            html = (target / "index.html").read_text(encoding="utf-8")
            self.assertIn("32-bit range", html)
            self.assertIn("5 runs per scenario", html)
            with (target / "summary.csv").open(encoding="utf-8", newline="") as f:
                self.assertEqual([r["trials"] for r in csv.DictReader(f)], ["5"] * 4)

    def test_batch_sampling_is_reproducible_and_paired(self):
        def sample(seed):
            return compare(1, strategy="shared", stock=6, sample_size=11, sampler_seed=seed)

        first, second = sample(42), sample(43)
        self.assertEqual(first, compare(1, strategy="shared", stock=6, sample_size=11))
        self.assertEqual(second, sample(43))
        self.assertNotEqual(first[0].initial.rng, second[0].initial.rng)
        for runs in (first, second):
            seeds = [s.initial.rng for s in runs]
            self.assertEqual(seeds, seeds[:11] * 4)
        for invalid in (True, -1, 0.5):
            with self.assertRaises(ValueError):
                sample(invalid)
        with self.assertRaises(ValueError):
            compare(strategy="shared", sampler_seed=43)

    def test_batch_report_and_replay_metadata(self):
        batches = [compare(1, strategy="shared", stock=6, sample_size=20, sampler_seed=seed)
                   for seed in (42, 43, 44)]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "batches"
            export_batches(iter(batches), target)
            with (target / "batches.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 12)
            html = (target / "index.html").read_text(encoding="utf-8")
            rates = []
            for index, runs in enumerate(batches, 1):
                folder = target / f"batch-{index}"
                bundle = json.loads((folder / "replay.json").read_text(encoding="utf-8"))
                self.assertEqual(bundle["sampling"]["sampler_seed"], 41 + index)
                self.assertEqual(bundle["runs"][0]["initial"], runs[0].initial.checkpoint())
                self.assertIn(f"batch-{index}/index.html", html)
                count = sum(s.route_completed for s in runs[-20:])
                self.assertEqual(int(rows[4 * index - 1]["a_only"]), count)
                rates.append(count / 20)
            avg = sum(rates) / 3
            sd = (sum((rate - avg)**2 for rate in rates) / 2)**0.5
            self.assertIn(f"{avg:.3%}</strong></td><td>{min(rates):.2%}", html)
            self.assertIn(f"{max(rates):.2%}</td><td>{100 * sd:.2f}", html)
            with self.assertRaises(FileExistsError):
                export_batches(batches, target)
            with self.assertRaises(ValueError):
                export_batches([batches[0], batches[0]], target / "duplicate")
            with self.assertRaises(ValueError):
                export_batches([batches[0], compare(1, strategy="shared", sample_size=4,
                                                    sampler_seed=45)], target / "different")

    def test_opening_priority_tracks_the_actor_across_cycles(self):
        for cycles, expected in ((1, (2, 0)), (2, (0, 2))):
            runs = compare(cycles, strategy="shared", stock=4 * cycles + 2)
            shop = priority_counts(runs)[-1]
            self.assertEqual(shop["a_first"], 1)
            self.assertEqual(shop["same_priority"], expected[0])
            self.assertEqual((shop["first_only"], shop["second_only"]), expected)
            self.assertEqual((shop["first_finished"], shop["second_finished"]), expected)
        with self.assertRaises(ValueError):
            priority_counts(compare(1, strategy="competition"))

    def test_priority_counts_distinguish_delivery_from_completion(self):
        for stock, key in ((4, "neither"), (8, "both")):
            runs = compare(1, strategy="shared", stock=stock)
            self.assertEqual(priority_counts(runs)[-1][key], 2)
        patch = priority_counts(compare(51, strategy="shared"))[1]
        self.assertEqual(patch["both"], 2)
        self.assertEqual(patch["first_finished"] + patch["second_finished"], 2)
        low = priority_counts(compare(1, strategy="shared", stock=6, starting_cash=7))[-1]
        self.assertEqual((low["first_only"], low["second_only"]), (1, 1))

    def test_priority_report_pools_batches(self):
        batches = [compare(3, strategy="shared", stock=14, sample_size=8, sampler_seed=i)
                   for i in (42, 43)]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "priority"
            export_batches(batches, target)
            for root, runs in ((target, batches[0] + batches[1]), (target / "batch-1", batches[0])):
                with (root / "priority.csv").open(encoding="utf-8", newline="") as f:
                    rows = list(csv.DictReader(f))
                expected = priority_counts(runs)
                self.assertEqual(rows, [{k: str(v) for k, v in row.items()} for row in expected])
                self.assertIn("priority.csv", (root / "index.html").read_text(encoding="utf-8"))
                for row in expected:
                    self.assertEqual(sum(row[k] for k in ("first_only", "second_only", "both", "neither")),
                                     row["trials"])

    def test_invalid_arguments(self):
        for value in (True, 0, -1, 1.5):
            with self.subTest(cycles=value), self.assertRaises(ValueError):
                compare(value)
        with self.assertRaises(ValueError):
            compare(stock=-1)

    def test_reproduce_export_and_protect_previous_output(self):
        runs = compare()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "run"
            export(runs, target)
            source = (target / "replay.json").read_text(encoding="utf-8")
            bundle = json.loads(source)
            for item in bundle["runs"]:
                end, events = run(
                    World.restore(item["initial"]),
                    bundle["commands_per_cycle"] * bundle["attempts"],
                )
                self.assertEqual(end.checkpoint(), item["final"])
                self.assertEqual([list(e) for e in events], item["events"])
            with (target / "metrics.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(bundle["format_version"], 2)
            self.assertEqual(len(rows), 12)
            self.assertEqual(rows[6]["fee_recipient"], "treasury")
            self.assertEqual(rows[9]["fee_recipient"], "shop")
            self.assertIn("t5 buy (cash)", rows[1]["rejections"])
            self.assertEqual(rows[1]["completed"], "False")
            for row, cycle in zip(rows, (c for s in runs for c in s.cycles), strict=True):
                self.assertEqual(int(row["cash_change"]), cycle.cash_change)
                self.assertEqual(int(row["shop"]), cycle.shop)
                self.assertEqual(int(row["treasury"]), cycle.treasury)
            html = (target / "index.html").read_text(encoding="utf-8")
            self.assertEqual(html.count("<details>"), 12)
            self.assertIn("t5 buy (cash)", html)
            with self.assertRaises(FileExistsError):
                export(compare(1), target)
            self.assertEqual((target / "replay.json").read_text(encoding="utf-8"), source)
