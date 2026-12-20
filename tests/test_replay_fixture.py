"""Validate saved and resumed reference data without running an engine."""

import json
import unittest
from pathlib import Path


FIXTURES = Path(__file__).parent / "fixtures"
LEDGER = json.loads((FIXTURES / "ledger.json").read_text(encoding="utf-8"))
REPLAY = json.loads((FIXTURES / "replay.json").read_text(encoding="utf-8"))
PATCH = LEDGER["cases"]["profitable_patch"]


def compact(value):
    # The reference compares JSON strings with a fixed field order.
    return json.dumps(value, separators=(",", ":"))


def expected_world(tick, seq, balances, job=None):
    return {
        "tick": tick,
        "seq": seq,
        "rng": LEDGER["seed"],
        "stock": LEDGER["stock"],
        "cap": LEDGER["capacity"],
        "yieldQty": PATCH["yield_qty"],
        "fee": PATCH["fee"],
        "shop": balances["shop"],
        "treasury": balances["treasury"],
        "agents": {
            "A": {"cash": balances["A"], "ore": 0, "blade": 0, "job": job},
            "B": {"cash": balances["B"], "ore": 0, "blade": 0, "job": None},
        },
    }


class ReplayFixture(unittest.TestCase):
    def setUp(self):
        self.saved = REPLAY["checkpoint"]
        self.restored = json.loads(compact(self.saved["w"]))
        self.tail = REPLAY["expected_resume"]

    def test_pending_blade_survives_serialization(self):
        start = LEDGER["initial"]
        paid = {**start, "A": start["A"] - 8, "shop": start["shop"] + 8}
        job = {"due": 3, "item": "blade", "qty": 1}
        self.assertEqual(compact(self.restored), compact(expected_world(2, 2, paid, job)))
        self.assertEqual(REPLAY["resume_commands"], LEDGER["commands"][self.restored["tick"]:])

    def test_expected_final_state_matches_full_cycle(self):
        full = expected_world(4, 6, PATCH["expected"])
        self.assertEqual(compact(self.tail["w"]), compact(full))

    def test_event_history_matches_full_cycle(self):
        self.assertEqual(len(self.saved["events"]), self.restored["seq"])
        history = self.saved["events"] + self.tail["events"]
        full = [
            [1, 1, "A", "buy", "ok"],
            [2, 2, "A", "craft", "ok"],
            [3, 3, "A", "complete", "blade+1"],
            [4, 3, "A", "salvage", "ok"],
            [5, 4, "A", "complete", "ore+3"],
            [6, 4, "A", "sell", "ok"],
        ]
        self.assertEqual(compact(history), compact(full))


class BranchFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads((FIXTURES / "branches.json").read_text(encoding="utf-8"))

    def test_fee_branch_keeps_original_replay(self):
        case = self.cases["fee_branch"]
        before = compact(REPLAY)
        parent = REPLAY["checkpoint"]["w"]
        original = REPLAY["expected_resume"]
        self.assertEqual(case["after_tick"], parent["tick"])
        self.assertEqual(case["changes"], {"fee": 1})
        self.assertEqual(case["commands"], REPLAY["resume_commands"])
        self.assertEqual(parent["fee"], 0)
        self.assertEqual(original["w"]["fee"], 0)
        self.assertEqual(original["w"]["agents"]["A"]["cash"], 10)

        # Only the fee and the two affected balances differ from the free cycle.
        fork = json.loads(compact(original))
        fork["w"].update(case["changes"])
        fork["w"]["agents"]["A"]["cash"] -= 1
        fork["w"]["treasury"] += 1
        self.assertEqual(compact(case["expected"]), compact(fork))
        self.assertEqual(compact(REPLAY), before)

    def test_fee_branch_matches_remedy(self):
        remedy = LEDGER["cases"]["fee_remedy"]
        final = expected_world(4, 6, remedy["expected"])
        final["fee"] = remedy["fee"]
        self.assertEqual(self.cases["fee_branch"]["expected"]["w"], final)

    def test_salvage_checkpoint_records_original_quantity(self):
        case = self.cases["yield_branch"]
        self.assertEqual(case["after_tick"], 3)
        # The blade completes before salvage schedules the ore delivery.
        pending = json.loads(compact(REPLAY["checkpoint"]["w"]))
        pending.update(tick=3, seq=4)
        pending["agents"]["A"]["job"] = {"due": 4, "item": "ore", "qty": 3}
        self.assertEqual(compact(case["checkpoint"]), compact(pending))

    def test_pending_delivery_uses_promised_quantity(self):
        case = self.cases["yield_branch"]
        self.assertEqual(case["changes"], {"yieldQty": 2})
        self.assertEqual(case["commands"], [{}])  # No sale on the delivery tick.
        final = json.loads(compact(case["checkpoint"]))
        job = final["agents"]["A"]["job"]
        final.update(case["changes"], tick=job["due"], seq=5)
        final["agents"]["A"].update(ore=job["qty"], job=None)
        self.assertEqual(compact(case["expected"]["w"]), compact(final))
        self.assertEqual(case["expected"]["events"], [[5, 4, "A", "complete", "ore+3"]])
