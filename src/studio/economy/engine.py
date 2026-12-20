"""One deterministic tick of the two-agent economy."""

from collections.abc import Iterable, Mapping
from copy import deepcopy
from typing import NamedTuple

from studio.core.scheduling import priority_order

from .state import Agent, Job, World

BATCH = 2
BUY_COST = 8
SALE_PRICE = 3


class Event(NamedTuple):
    seq: int
    tick: int
    actor: str
    kind: str
    result: str


def _resolve(w: World, a: Agent, operation: str) -> str:
    """Validate all terms before applying any part of an action."""
    if a.job is not None:
        return "busy"

    if operation == "buy":
        if w.stock is not None and w.stock < BATCH:
            return "stock"
        if a.cash < BUY_COST:
            return "cash"
        if a.ore + a.blade + BATCH > w.cap:
            return "capacity"
        if w.stock is not None:
            w.stock -= BATCH
        a.cash -= BUY_COST
        w.shop += BUY_COST
        a.ore += BATCH

    elif operation == "craft":
        if a.ore < BATCH:
            return "ore"
        a.ore -= BATCH
        a.job = Job(w.tick + 1, "blade", 1)

    elif operation == "salvage":
        if not a.blade:
            return "blade"
        if a.cash < w.fee:
            return "cash"
        if a.ore + a.blade - 1 + w.yield_qty > w.cap:
            return "capacity"
        a.blade -= 1
        a.cash -= w.fee
        if w.fee_recipient == "shop":
            w.shop += w.fee
        else:
            w.treasury += w.fee
        a.job = Job(w.tick + 1, "ore", w.yield_qty)

    elif operation == "sell":
        if not a.ore:
            return "ore"
        proceeds = SALE_PRICE * a.ore
        if w.shop < proceeds:
            return "liquidity"
        w.shop -= proceeds
        a.cash += proceeds
        a.ore = 0

    else:
        return "invalid"
    return "ok"


def step(previous: World, commands: Mapping[str, str]) -> tuple[World, list[Event]]:
    """Resolve one command per actor on a candidate copy of the previous state."""
    previous.validate()
    if not commands.keys() <= previous.agents.keys():
        raise ValueError("Unknown actor")
    if not all(isinstance(op, str) for op in commands.values()):
        raise ValueError("Expected operation names")

    w = deepcopy(previous)
    w.tick += 1
    events = []

    def emit(actor: str, kind: str, result: str) -> None:
        w.seq += 1
        events.append(Event(w.seq, w.tick, actor, kind, result))

    # All deliveries precede all commands, even for the lowest-priority agent.
    for actor in sorted(w.agents):
        agent = w.agents[actor]
        job = agent.job
        if job is not None and job.due == w.tick:
            if job.item == "ore":
                agent.ore += job.qty
            else:
                agent.blade += job.qty
            agent.job = None
            emit(actor, "complete", f"{job.item}+{job.qty}")

    order, w.rng = priority_order(commands, w.rng)
    for actor in order:
        operation = commands[actor]
        emit(actor, operation, _resolve(w, w.agents[actor], operation))

    w.validate()
    if w.money() != previous.money():
        raise RuntimeError("Currency conservation failed")
    return w, events


def run(world: World, ticks: Iterable[Mapping[str, str]]) -> tuple[World, list[Event]]:
    """Run scripted ticks and return the last world and ordered event history."""
    history = []
    for commands in ticks:
        world, events = step(world, commands)
        history.extend(events)
    return world, history
