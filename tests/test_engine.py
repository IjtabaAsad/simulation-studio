"""Execute the Python engine against the frozen reference examples."""

import json
import sys
import unittest
from dataclasses import replace
from pathlib import Path

# Support unittest discovery from a fresh offline checkout.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from studio.economy import Agent, Job, World, run, step


def fixture(name):
    path = ROOT / "tests" / "fixtures" / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def balances(w):
    return {**{k: a.cash for k, a in w.agents.items()}, "shop": w.shop, "treasury": w.treasury}


def inventory(agent):
    return {"ore": agent.ore, "blade": agent.blade}


def encoded(value):
    return json.dumps(value, separators=(",", ":"))


LEDGER = fixture("ledger")
CYCLE = LEDGER["commands"]


class ReferenceRuns(unittest.TestCase):
    def assert_trace(self, world, events, expected):
        self.assertEqual(encoded(world.checkpoint()), encoded(expected["w"]))
        self.assertEqual(encoded(events), encoded(expected["events"]))

    def test_ledger_cycles(self):
        for name, case in (LEDGER["cases"] | LEDGER["rejection_cases"]).items():
            with self.subTest(name=name):
                initial = case.get("initial", LEDGER["initial"])
                start = World(
                    agents={actor: Agent(initial[actor]) for actor in ("A", "B")},
                    shop=initial["shop"], treasury=initial["treasury"],
                    stock=case.get("stock", LEDGER["stock"]),
                    cap=case.get("capacity", LEDGER["capacity"]),
                    rng=LEDGER["seed"], yield_qty=case["yield_qty"], fee=case["fee"],
                )
                commands = CYCLE + case.get("extra_commands", [])
                end, events = run(start, commands)
                actions = [e for e in events if e.kind != "complete"]
                self.assertEqual([e.kind for e in actions], [cmd["A"] for cmd in commands])
                self.assertEqual(
                    [e.result for e in actions], case.get("results", ["ok"] * len(commands))
                )
                self.assertEqual(balances(end), case["expected"])
                self.assertEqual(end.money(), start.money())
                self.assertEqual(end.stock, case.get("final_stock"))
                self.assertEqual(inventory(end.agents["A"]),
                                 case.get("inventory_A", {"ore": 0, "blade": 0}))
                self.assertIsNone(end.agents["A"].job)
                self.assertEqual(end.agents["B"], start.agents["B"])

    def test_conflict_is_independent_of_command_order(self):
        case = fixture("stock_conflict")
        start = World(stock=case["stock"], rng=case["seed"])
        runs = [step(start, dict(pairs)) for pairs in case["command_orders"]]
        self.assertEqual(runs[0], runs[1])
        end, events = runs[0]
        actual = {
            "tick": end.tick, "seq": end.seq, "rng": end.rng, "stock": end.stock,
            "balances": balances(end),
            "inventory": {k: inventory(a) for k, a in end.agents.items()},
            "events": [list(e) for e in events],
        }
        self.assertEqual(actual, case["expected"])
        self.assertEqual(start, World(stock=2, rng=42))

    def test_replay_from_json_checkpoint(self):
        case = fixture("replay")
        mid, prefix = run(World(), CYCLE[:2])
        self.assert_trace(mid, prefix, case["checkpoint"])
        restored = World.restore(json.loads(encoded(mid.checkpoint())))
        end, tail = run(restored, case["resume_commands"])
        self.assert_trace(end, tail, case["expected_resume"])
        full, history = run(World(), CYCLE)
        self.assertEqual(encoded(full.checkpoint()), encoded(end.checkpoint()))
        self.assertEqual(encoded(history), encoded(prefix + tail))

    def test_fee_fork_leaves_original_unchanged(self):
        case = fixture("branches")["fee_branch"]
        mid, _ = run(World(), CYCLE[:case["after_tick"]])
        before = encoded(mid.checkpoint())
        branch = replace(mid, **case["changes"])
        end, events = run(branch, case["commands"])
        self.assert_trace(end, events, case["expected"])
        self.assertEqual(encoded(mid.checkpoint()), before)
        original, history = run(mid, case["commands"])
        self.assert_trace(original, history, fixture("replay")["expected_resume"])

    def test_yield_fork_honors_existing_job(self):
        case = fixture("branches")["yield_branch"]
        pending, _ = run(World(), CYCLE[:case["after_tick"]])
        self.assertEqual(pending.checkpoint(), case["checkpoint"])
        branch = replace(pending, yield_qty=case["changes"]["yieldQty"])
        end, events = run(branch, case["commands"])
        self.assert_trace(end, events, case["expected"])
        self.assertEqual(pending.checkpoint(), case["checkpoint"])


class TickRules(unittest.TestCase):
    def test_reversed_priority_and_restored_rng(self):
        # The second draw from this seed favors B, the first favors A.
        start = World(stock=2, rng=3)
        first, rejected = step(start, {"A": "craft", "B": "craft"})
        self.assertEqual([e.actor for e in rejected], ["A", "B"])
        self.assertEqual(first.rng, 1018897798)
        restored = World.restore(first.checkpoint())
        end, events = step(restored, {"A": "buy", "B": "buy"})
        self.assertEqual(end.rng, 2365144877)
        self.assertEqual([e.actor for e in events], ["B", "A"])
        self.assertEqual(end.agents["B"].ore, 2)
        self.assertEqual(end.agents["A"].cash, 9)

    def test_completions_before_contested_sale(self):
        start = World(shop=3, agents={
            actor: Agent(job=Job(1, "ore", 1)) for actor in ("B", "A")
        })
        end, events = step(start, {"B": "sell", "A": "sell"})
        self.assertEqual([(e.actor, e.result) for e in events], [
            ("A", "ore+1"), ("B", "ore+1"), ("A", "ok"), ("B", "liquidity"),
        ])
        self.assertEqual(end.shop, 0)
        self.assertEqual(end.agents["B"], Agent(ore=1))

    def test_rejections_leave_resources_untouched(self):
        for start, op, reason in [
            (World(stock=1), "buy", "stock"),
            (World(stock=2, cap=1), "buy", "capacity"),
            (World(stock=2, agents={"A": Agent(7), "B": Agent()}), "buy", "cash"),
            (World(), "salvage", "blade"),
            (World(), "unknown", "invalid"),
            (World(agents={"A": Agent(job=Job(2, "ore", 1)), "B": Agent()}), "buy", "busy"),
        ]:
            with self.subTest(reason=reason):
                before = start.checkpoint()
                end, events = step(start, {"A": op})
                self.assertEqual(end.checkpoint(), {**before, "tick": 1, "seq": 1})
                self.assertEqual(events[0].result, reason)
                self.assertEqual(start.checkpoint(), before)

    def test_shop_fee_credits_only_on_accepted_salvage(self):
        start = World(fee=1, fee_recipient="shop")
        mid, _ = run(start, CYCLE[:2])
        for conditions, reason in [({"fee": 2}, "cash"), ({"cap": 2}, "capacity")]:
            with self.subTest(reason=reason):
                rejected, events = step(replace(mid, **conditions), {"A": "salvage"})
                self.assertEqual(events[-1].result, reason)
                self.assertEqual(balances(rejected), balances(mid))
                self.assertEqual(rejected.agents["A"], Agent(cash=1, blade=1))
        accepted, events = step(mid, {"A": "salvage"})
        self.assertEqual(events[-1].result, "ok")
        self.assertEqual(balances(accepted), {"A": 0, "B": 9, "shop": 109, "treasury": 0})
        self.assertEqual(mid.shop, 108)

    def test_fee_recipient_survives_checkpoint_and_defaults_to_treasury(self):
        mid, _ = run(World(fee=1), CYCLE[:2])
        legacy = mid.checkpoint()
        self.assertNotIn("feeRecipient", legacy)
        original = World.restore(legacy)
        self.assertEqual(original.fee_recipient, "treasury")
        branch = replace(mid, fee_recipient="shop")
        restored = World.restore(json.loads(encoded(branch.checkpoint())))
        self.assertEqual(restored, branch)
        self.assertEqual(run(restored, CYCLE[2:])[0].shop, 100)
        self.assertEqual(run(original, CYCLE[2:])[0].shop, 99)
        with self.assertRaises(ValueError):
            World.restore({**legacy, "feeRecipient": "missing"})

    def test_integer_limits_and_failed_tick(self):
        for fields in ({"fee": 0.5}, {"shop": True}, {"stock": -1}, {"rng": 2**32}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                World(**fields)
        start = World(shop=2**53 - 1, stock=2)
        before = start.checkpoint()
        with self.assertRaises(ValueError):
            step(start, {"A": "buy"})
        self.assertEqual(start.checkpoint(), before)

    def test_reject_invalid_checkpoint_and_unknown_actor(self):
        snapshot = World().checkpoint()
        del snapshot["rng"]
        with self.assertRaises(ValueError):
            World.restore(snapshot)
        with self.assertRaises(ValueError):
            step(World(), {"C": "buy"})
