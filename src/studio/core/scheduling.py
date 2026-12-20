"""Deterministic scheduling for the two-actor reference model."""

from collections.abc import Iterable


def priority_order(actors: Iterable[str], rng: int) -> tuple[list[str], int]:
    """Consume one unsigned 32-bit draw only when two actors contend."""
    order = sorted(actors)
    if len(order) > 2:
        raise ValueError("Only two contenders are supported")
    if len(order) == 2:
        rng = (1664525 * rng + 1013904223) % (1 << 32)
        if rng >= 1 << 31:
            order.reverse()
    return order, rng
