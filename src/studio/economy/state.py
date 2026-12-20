"""Typed state and JSON-compatible checkpoints for the ore economy."""

from dataclasses import asdict, dataclass, field
from typing import Literal

# Stay within the exact integer range of the reference JSON consumer.
MAX_INTEGER = (1 << 53) - 1


def _check_int(name: str, value: int, maximum: int = MAX_INTEGER) -> None:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"{name} must be an integer between 0 and {maximum}")


@dataclass(frozen=True, slots=True)
class Job:
    due: int
    item: str
    qty: int


@dataclass(slots=True)
class Agent:
    cash: int = 9
    ore: int = 0
    blade: int = 0
    job: Job | None = None


@dataclass(slots=True)
class World:
    tick: int = 0
    seq: int = 0
    rng: int = 42
    stock: int | None = None
    cap: int = 4
    yield_qty: int = 3
    fee: int = 0
    shop: int = 100
    treasury: int = 0
    agents: dict[str, Agent] = field(default_factory=lambda: {"A": Agent(), "B": Agent()})
    fee_recipient: Literal["treasury", "shop"] = "treasury"

    def __post_init__(self) -> None:
        self.validate()

    def money(self) -> int:
        return self.shop + self.treasury + sum(a.cash for a in self.agents.values())

    def validate(self) -> None:
        for name in ("tick", "seq", "cap", "yield_qty", "fee", "shop", "treasury"):
            _check_int(name, getattr(self, name))
        _check_int("rng", self.rng, (1 << 32) - 1)
        if self.stock is not None:
            _check_int("stock", self.stock)
        if self.fee_recipient not in ("treasury", "shop"):
            raise ValueError("Fee recipient must be treasury or shop")
        if not self.yield_qty:
            raise ValueError("Salvage yield must be positive")
        if set(self.agents) != {"A", "B"} or self.agents["A"] is self.agents["B"]:
            raise ValueError("Expected distinct agents A and B")
        for actor, agent in self.agents.items():
            for name in ("cash", "ore", "blade"):
                _check_int(f"{actor}.{name}", getattr(agent, name))
            occupied = agent.ore + agent.blade
            job = agent.job
            if job is not None:
                _check_int("due", job.due)
                _check_int("qty", job.qty)
                if job.due <= self.tick or job.item not in ("ore", "blade") or not job.qty:
                    raise ValueError("Invalid pending job")
                occupied += job.qty
            if occupied > self.cap:
                raise ValueError(f"{actor} exceeds inventory capacity")

    def checkpoint(self) -> dict:
        """Return an independent snapshot using the reference field names."""
        self.validate()
        data = asdict(self)
        recipient = data.pop("fee_recipient")
        # Keep legacy treasury checkpoints byte-compatible with the reference.
        if recipient != "treasury":
            data["feeRecipient"] = recipient
        return {("yieldQty" if k == "yield_qty" else k): v for k, v in data.items()}

    @classmethod
    def restore(cls, snapshot: dict) -> "World":
        """Rebuild typed records without mutating the decoded checkpoint."""
        data = dict(snapshot)
        recipient = data.pop("feeRecipient", "treasury")
        if set(data) != {"tick", "seq", "rng", "stock", "cap", "yieldQty", "fee",
                        "shop", "treasury", "agents"}:
            raise ValueError("Unexpected checkpoint fields")
        agents = {}
        for actor, record in data.pop("agents").items():
            if set(record) != {"cash", "ore", "blade", "job"}:
                raise ValueError("Unexpected agent fields")
            job = record["job"]
            agents[actor] = Agent(record["cash"], record["ore"], record["blade"],
                                  None if job is None else Job(**job))
        return cls(
            yield_qty=data.pop("yieldQty"), agents=agents, fee_recipient=recipient, **data
        )
