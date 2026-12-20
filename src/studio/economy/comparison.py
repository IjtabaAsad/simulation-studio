"""Paired runs of the same scripted strategy at equal tick horizons."""

from collections.abc import Iterator
from dataclasses import dataclass, replace
from functools import cached_property
from itertools import chain, repeat
from random import Random

from .engine import BUY_COST, Event, run, step
from .state import Agent, World

OPERATIONS = ("buy", "craft", "salvage", "sell")
STRATEGIES = {
    "salvage": OPERATIONS, "trade": ("buy", "sell"),
    "mixed": OPERATIONS, "competition": OPERATIONS, "shared": OPERATIONS,
}
TWO_PLAYER = ("competition", "shared")
# The first contested tick gives A priority with 42 and B priority with 1000.
COMPETITION_SEEDS = (42, 1000)
SAMPLE_SEED = 42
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
    b_cash: int
    b_cash_change: int
    b_ore: int
    b_blades: int

    def completed_by(self, actor: str) -> bool:
        """An idle actor does not earn a completed cycle."""
        commands = [e for e in self.events if e.actor == actor and e.kind != "complete"]
        return bool(commands) and all(e.result == "ok" for e in commands)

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
    minimum_cash: int | None = None
    cash_blocker: Event | None = None
    seed_range: tuple[int, int] | None = None
    sample_size: int | None = None
    sampler_seed: int = SAMPLE_SEED

    @property
    def is_sweep(self) -> bool:
        return self.seed_range is not None or self.sample_size is not None

    @property
    def label(self) -> str:
        return f"{self.name} ({self.initial.rng})" if self.strategy in TWO_PLAYER else self.name

    @property
    def purchases(self) -> tuple[Event, ...]:
        """Final purchase attempts in actual settlement order."""
        if self.progression is None:
            return ()
        return tuple(e for e in self.progression.events if e.kind == "buy")

    def delivered(self, actor: str) -> int:
        """Count new blades delivered during the final phase only."""
        if self.progression is None:
            return 0
        return sum(e.actor == actor and e.kind == "complete" and e.result == "blade+1"
                   for e in self.progression.events)

    def cycles_completed_by(self, actor: str) -> int:
        return sum(row.completed_by(actor) for row in self.cycles)

    def _finished(self, actor: str) -> bool:
        if self.cycles_completed_by(actor) != len(self.cycles):
            return False
        return self.progression is None or (
            self.progression.completed_by(actor) and self.delivered(actor) == 1
        )

    @cached_property
    def route_completed(self) -> bool:
        return self._finished("A")

    @cached_property
    def b_route_completed(self) -> bool:
        return self._finished("B")

    @property
    def ledger(self) -> tuple[Cycle, ...]:
        return self.cycles + (self.progression,) if self.progression else self.cycles

    @property
    def net(self) -> int:
        return self.final.agents["A"].cash - self.initial.agents["A"].cash

    @property
    def completed(self) -> int:
        return sum(row.completed for row in self.cycles)


def cycle_commands(strategy: str) -> list[dict[str, str]]:
    actors = ("A", "B") if strategy == "shared" else ("A",)
    return [dict.fromkeys(actors, op) for op in STRATEGIES[strategy]]


def final_commands(strategy: str) -> list[dict[str, str]]:
    """Wait one tick for the retained blade to be delivered."""
    if strategy not in ("mixed", *TWO_PLAYER):
        return []
    actors = ("A", "B") if strategy in TWO_PLAYER else ("A",)
    return [dict.fromkeys(actors, "buy"), dict.fromkeys(actors, "craft"), {}]


def _phases(count: int, strategy: str) -> Iterator[list[dict[str, str]]]:
    yield from repeat(cycle_commands(strategy), count)
    finish = final_commands(strategy)
    if finish:
        yield finish


def _mixed_minimum(
    initial: World, count: int, strategy: str
) -> tuple[int | None, Event | None]:
    """Measure A's peak spending on a funded route, stopping at A's first rejection."""
    # Cover every charge even without sales. Until a rejection, changing only
    # A's opening cash shifts every A balance equally and leaves all prices fixed.
    budget = count * (BUY_COST + initial.fee) + BUY_COST
    funded = replace(initial.agents["A"], cash=budget)
    current = replace(initial, agents={**initial.agents, "A": funded})
    lowest = budget
    for commands in chain.from_iterable(_phases(count, strategy)):
        current, events = step(current, commands)
        for event in events:
            if event.actor == "A" and event.kind != "complete" and event.result != "ok":
                return None, event
        lowest = min(lowest, current.agents["A"].cash)
    return budget - lowest, None


def _simulate(
    name: str, initial: World, count: int, strategy: str,
    seed_range: tuple[int, int] | None, sample_size: int | None, sampler_seed: int,
) -> Scenario:
    current = initial
    rows = []
    for number, phase in enumerate(_phases(count, strategy), start=1):
        previous = current
        current, events = run(previous, phase)
        agent = current.agents["A"]
        b = current.agents["B"]
        rows.append(Cycle(
            number=number, tick=current.tick,
            b_cash=b.cash, b_cash_change=b.cash - previous.agents["B"].cash,
            b_ore=b.ore, b_blades=b.blade,
            cash=agent.cash, cash_change=agent.cash - previous.agents["A"].cash,
            shop=current.shop, shop_change=current.shop - previous.shop,
            treasury=current.treasury, treasury_change=current.treasury - previous.treasury,
            stock=current.stock, ore=agent.ore, blades=agent.blade, events=tuple(events),
        ))
    if len(rows) > count:
        progression = rows.pop()
        minimum, blocker = _mixed_minimum(initial, count, strategy)
        return Scenario(name, initial, current, tuple(rows), strategy, progression,
                        minimum_cash=minimum, cash_blocker=blocker,
                        seed_range=seed_range, sample_size=sample_size, sampler_seed=sampler_seed)
    return Scenario(name, initial, current, tuple(rows), strategy)


def stratified_seeds(size: int, sampler_seed: int = SAMPLE_SEED) -> Iterator[int]:
    """Choose one seed per disjoint interval without touching the simulation RNG."""
    space = 1 << 32
    if type(size) is not int or not 1 <= size <= space:
        raise ValueError("Sample size must be an integer from 1 to 4294967296")
    if type(sampler_seed) is not int or sampler_seed < 0:
        raise ValueError("Sampler seed must be a nonnegative integer")
    sampler = Random(sampler_seed)
    for i in range(size):
        yield sampler.randrange(i * space // size, (i + 1) * space // size)


def compare(
    cycles: int = 3, *, stock: int | None = None, strategy: str = "salvage", starting_cash: int = 9,
    seed_range: tuple[int, int] | None = None, sample_size: int | None = None,
    sampler_seed: int = SAMPLE_SEED,
) -> tuple[Scenario, ...]:
    """Attempt the full strategy each cycle, including after any rejection."""
    if strategy not in STRATEGIES:
        raise ValueError("Unknown trading strategy")
    if type(cycles) is not int or cycles < 1:
        raise ValueError("cycles must be a positive integer")
    seeds = COMPETITION_SEEDS if strategy in TWO_PLAYER else (42,)
    if sample_size is None and sampler_seed != SAMPLE_SEED:
        raise ValueError("A sampler seed requires a sample size")
    if sample_size is not None:
        if strategy != "shared" or seed_range is not None:
            raise ValueError("Sampling requires shared runs without a consecutive seed range")
        seeds = tuple(stratified_seeds(sample_size, sampler_seed))
    elif seed_range is not None:
        if strategy != "shared":
            raise ValueError("A seed range requires the shared strategy")
        first, last = seed_range
        if type(first) is not int or type(last) is not int or not 0 <= first <= last < 2**32:
            raise ValueError("Expected ordered seed endpoints from 0 to 4294967295")
        seeds = range(first, last + 1)
    return tuple(
        _simulate(
            name, World(rng=seed, stock=stock, yield_qty=qty, fee=fee, fee_recipient=recipient,
                        agents={"A": Agent(cash=starting_cash), "B": Agent()}),
            cycles, strategy, seed_range, sample_size, sampler_seed,
        )
        for name, qty, fee, recipient in SCENARIOS
        for seed in seeds
    )


def completion_counts(runs: tuple[Scenario, ...]) -> list[dict]:
    """Count mutually exclusive full-route outcomes for each shared scenario."""
    counts = {}
    for s in runs:
        row = counts.setdefault(s.name, dict(scenario=s.name, trials=0, a_only=0, b_only=0,
                                             both=0, neither=0))
        row["trials"] += 1
        if s.route_completed:
            outcome = "both" if s.b_route_completed else "a_only"
        else:
            outcome = "b_only" if s.b_route_completed else "neither"
        row[outcome] += 1
    return list(counts.values())


def priority_counts(runs: tuple[Scenario, ...]) -> list[dict]:
    """Group new blade deliveries by the resolver's first purchase order."""
    counts = {}
    for s in runs:
        if s.strategy != "shared":
            raise ValueError("Opening priority requires both players from the first cycle")
        first, second = (e.actor for e in s.cycles[0].events if e.kind == "buy")
        if s.name not in counts:
            counts[s.name] = dict(scenario=s.name, trials=0, a_first=0, same_priority=0,
                                  first_only=0, second_only=0, both=0, neither=0,
                                  first_finished=0, second_finished=0)
        row = counts[s.name]
        row["trials"] += 1
        row["a_first"] += first == "A"
        row["same_priority"] += first == s.purchases[0].actor
        if s.delivered(first):
            outcome = "both" if s.delivered(second) else "first_only"
        else:
            outcome = "second_only" if s.delivered(second) else "neither"
        row[outcome] += 1
        finished = {"A": s.route_completed, "B": s.b_route_completed}
        row["first_finished"] += finished[first]
        row["second_finished"] += finished[second]
    return list(counts.values())
