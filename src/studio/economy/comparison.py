"""Paired runs of the same scripted strategy at equal tick horizons."""

from dataclasses import dataclass
from itertools import chain, repeat

from .engine import Event, run
from .state import World

OPERATIONS = ("buy", "craft", "salvage", "sell")
STRATEGIES = {"salvage": OPERATIONS, "trade": ("buy", "sell"), "mixed": OPERATIONS}
SCENARIOS = (
    ("Baseline", 2, 0, "treasury"),
    ("Patch", 3, 0, "treasury"),
    ("Treasury fee", 3, 1, "treasury"),
    ("Shop fee", 3, 1, "shop"),
)


@dataclass(frozen=True)
class Cycle:
    number: int
    tick: int
    cash: int
    cash_change: int
    shop: int
    shop_change: int
    treasury: int
    treasury_change: int
    stock: int | None
    ore: int
    blades: int
    events: tuple[Event, ...]

    @property
    def rejections(self) -> tuple[Event, ...]:
        return tuple(e for e in self.events if e.kind != "complete" and e.result != "ok")

    @property
    def completed(self) -> bool:
        return not self.rejections


@dataclass(frozen=True)
class Scenario:
    name: str
    initial: World
    final: World
    cycles: tuple[Cycle, ...]
    strategy: str = "salvage"
    progression: Cycle | None = None

    @property
    def ledger(self) -> tuple[Cycle, ...]:
        return self.cycles + (self.progression,) if self.progression else self.cycles

    @property
    def net(self) -> int:
        return self.final.agents["A"].cash - self.initial.agents["A"].cash

    @property
    def completed(self) -> int:
        return sum(row.completed for row in self.cycles)


def final_commands(strategy: str) -> list[dict[str, str]]:
    """Wait one tick for the retained blade to be delivered."""
    return [{"A": "buy"}, {"A": "craft"}, {}] if strategy == "mixed" else []


def _simulate(name: str, initial: World, count: int, strategy: str) -> Scenario:
    current = initial
    rows = []
    finish = final_commands(strategy)
    commands = [{"A": op} for op in STRATEGIES[strategy]]
    phases = chain(repeat(commands, count), [finish] if finish else [])
    for number, phase in enumerate(phases, start=1):
        previous = current
        current, events = run(previous, phase)
        agent = current.agents["A"]
        rows.append(Cycle(
            number=number, tick=current.tick,
            cash=agent.cash, cash_change=agent.cash - previous.agents["A"].cash,
            shop=current.shop, shop_change=current.shop - previous.shop,
            treasury=current.treasury, treasury_change=current.treasury - previous.treasury,
            stock=current.stock, ore=agent.ore, blades=agent.blade, events=tuple(events),
        ))
    progression = rows.pop() if finish else None
    return Scenario(name, initial, current, tuple(rows), strategy, progression)


def compare(
    cycles: int = 3, *, stock: int | None = None, strategy: str = "salvage"
) -> tuple[Scenario, ...]:
    """Attempt the full strategy each cycle, including after any rejection."""
    if strategy not in STRATEGIES:
        raise ValueError("Unknown trading strategy")
    if type(cycles) is not int or cycles < 1:
        raise ValueError("cycles must be a positive integer")
    return tuple(
        _simulate(
            name, World(stock=stock, yield_qty=qty, fee=fee, fee_recipient=recipient),
            cycles, strategy,
        )
        for name, qty, fee, recipient in SCENARIOS
    )
