"""Paired runs of the same scripted strategy at equal tick horizons."""

from dataclasses import dataclass

from .engine import Event, run
from .state import World

OPERATIONS = ("buy", "craft", "salvage", "sell")
STRATEGIES = {"salvage": OPERATIONS, "trade": ("buy", "sell")}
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

    @property
    def net(self) -> int:
        return self.final.agents["A"].cash - self.initial.agents["A"].cash

    @property
    def completed(self) -> int:
        return sum(row.completed for row in self.cycles)


def _simulate(name: str, initial: World, count: int, strategy: str) -> Scenario:
    current = initial
    rows = []
    for number in range(1, count + 1):
        previous = current
        current, events = run(previous, ({"A": op} for op in STRATEGIES[strategy]))
        agent = current.agents["A"]
        rows.append(Cycle(
            number=number, tick=current.tick,
            cash=agent.cash, cash_change=agent.cash - previous.agents["A"].cash,
            shop=current.shop, shop_change=current.shop - previous.shop,
            treasury=current.treasury, treasury_change=current.treasury - previous.treasury,
            stock=current.stock, ore=agent.ore, blades=agent.blade, events=tuple(events),
        ))
    return Scenario(name, initial, current, tuple(rows), strategy)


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
