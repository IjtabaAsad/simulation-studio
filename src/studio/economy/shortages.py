"""Measure consecutive stock rejections in a repeated two-player shop experiment."""

from dataclasses import replace

from .comparison import cycle_commands
from .engine import BATCH, run
from .state import World


def purchase_history(seed: int, rounds: int = 10) -> tuple[str, ...]:
    """Return the buyer in each round with one new batch and the shop fee."""
    if type(rounds) is not int or rounds < 1:
        raise ValueError("rounds must be a positive integer")
    world = World(rng=seed, stock=0, fee=1, fee_recipient="shop")
    commands = cycle_commands("shared")
    buyers = []
    for _ in range(rounds):
        world, events = run(replace(world, stock=world.stock + BATCH), commands)
        buys = [event for event in events if event.kind == "buy"]
        if [event.result for event in buys] != ["ok", "stock"]:
            raise ValueError("Expected one purchase and one stock rejection per round")
        buyers.append(buys[0].actor)
    return tuple(buyers)


def longest_misses(buyers: tuple[str, ...], actor: str) -> int:
    """Count the longest consecutive run of lost purchase attempts."""
    longest = current = 0
    for buyer in buyers:
        current = 0 if buyer == actor else current + 1
        longest = max(longest, current)
    return longest
