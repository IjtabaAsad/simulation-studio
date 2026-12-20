"""Check the reference data independently of the future tick engine."""

import json
import unittest
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "ledger.json"
LEDGER = json.loads(FIXTURE.read_text(encoding="utf-8"))


class LedgerFixtures(unittest.TestCase):
    def test_reference_cycle(self):
        self.assertEqual(
            LEDGER["commands"],
            [{"A": "buy"}, {"A": "craft"}, {"A": "salvage"}, {"A": "sell"}],
        )
        self.assertEqual(
            LEDGER["initial"], {"A": 9, "B": 9, "shop": 100, "treasury": 0}
        )
        self.assertEqual(
            {name: case["expected"]["A"] for name, case in LEDGER["cases"].items()},
            {"baseline": 7, "profitable_patch": 10, "fee_remedy": 9},
        )

    def check_transfers(self, name):
        case = LEDGER["cases"][name]
        start = LEDGER["initial"]
        end = case["expected"]
        fee = case["fee"]
        for value in (*start.values(), *end.values(), fee, case["yield_qty"]):
            self.assertIs(type(value), int)
            self.assertGreaterEqual(value, 0)

        # Two ore cost eight coins. The shop buys back each salvaged ore for three.
        proceeds = case["yield_qty"] * 3
        self.assertEqual(end["A"], start["A"] - 8 - fee + proceeds)
        self.assertEqual(end["shop"], start["shop"] + 8 - proceeds)
        self.assertEqual(end["treasury"], start["treasury"] + fee)
        self.assertEqual(end["B"], start["B"])
        self.assertEqual(sum(end.values()), sum(start.values()))

    def test_baseline(self):
        self.check_transfers("baseline")

    def test_profitable_patch(self):
        self.check_transfers("profitable_patch")

    def test_fee_remedy(self):
        self.check_transfers("fee_remedy")

    def test_finite_stock(self):
        case = LEDGER["rejection_cases"]["finite_stock"]
        patch = LEDGER["cases"]["profitable_patch"]
        for key in ("yield_qty", "fee", "expected"):
            self.assertEqual(case[key], patch[key])
        self.assertEqual(case["stock"], 2)
        self.assertEqual(case["final_stock"], 0)
        self.assertEqual(case["extra_commands"], [{"A": "buy"}])
        self.assertEqual(case["results"], ["ok"] * 4 + ["stock"])
        self.assertEqual(case["inventory_A"], {"ore": 0, "blade": 0})

    def check_blocked_salvage(self, case, reason):
        start = case.get("initial", LEDGER["initial"])
        self.assertEqual(case.get("extra_commands", []), [])
        self.assertEqual(case["results"], ["ok", "ok", reason, "ore"])
        self.assertEqual(case["inventory_A"], {"ore": 0, "blade": 1})
        # Only the first purchase moves money. The blade survives both rejections.
        self.assertEqual(
            case["expected"],
            {**start, "A": start["A"] - 8, "shop": start["shop"] + 8},
        )

    def test_capacity(self):
        case = LEDGER["rejection_cases"]["capacity"]
        self.assertEqual((case["capacity"], case["yield_qty"], case["fee"]), (2, 3, 0))
        self.assertEqual(case.get("initial", LEDGER["initial"]), LEDGER["initial"])
        self.check_blocked_salvage(case, "capacity")

    def test_insufficient_funds(self):
        case = LEDGER["rejection_cases"]["insufficient_funds"]
        self.assertEqual(case["initial"], {"A": 8, "B": 8, "shop": 100, "treasury": 0})
        self.assertEqual((case["yield_qty"], case["fee"]), (3, 1))
        self.assertGreaterEqual(LEDGER["capacity"], case["yield_qty"])
        self.check_blocked_salvage(case, "cash")


class StockConflict(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = FIXTURE.with_name("stock_conflict.json")
        cls.case = json.loads(path.read_text(encoding="utf-8"))
        cls.expected = cls.case["expected"]

    def test_both_command_orders(self):
        orders = self.case["command_orders"]
        self.assertEqual(orders, [[["A", "buy"], ["B", "buy"]],
                                  [["B", "buy"], ["A", "buy"]]])
        self.assertEqual(self.case["seed"], 42)
        # One unsigned 32-bit scheduling draw for two contenders.
        draw = (1664525 * self.case["seed"] + 1013904223) % (2**32)
        self.assertEqual(self.expected["rng"], draw)
        self.assertEqual((self.expected["tick"], self.expected["seq"]), (1, 2))
        for pairs in orders:
            with self.subTest(order=pairs):
                commands = dict(pairs)
                first, second = sorted(commands, reverse=draw >= 2**31)
                self.assertEqual((first, second), ("A", "B"))
                self.assertEqual(self.expected["events"], [
                    [1, 1, first, commands[first], "ok"],
                    [2, 1, second, commands[second], "stock"],
                ])

    def test_only_winner_pays_and_receives_ore(self):
        start = LEDGER["initial"]
        self.assertEqual(self.case["stock"], 2)
        self.assertEqual(self.expected["stock"], 0)
        self.assertEqual(self.expected["inventory"], {
            "A": {"ore": 2, "blade": 0},
            "B": {"ore": 0, "blade": 0},
        })
        self.assertEqual(self.expected["balances"], {
            **start, "A": start["A"] - 8, "shop": start["shop"] + 8,
        })
