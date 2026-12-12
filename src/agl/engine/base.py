"""Layer 1: Deterministic Game Kernel and Event Sourcing primitives."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class ToolSpec:
    """Typed action schema dynamically exposed to an agent for the current turn."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class MatchEvent:
    """Immutable event record stored in the event-sourced match log."""

    seq: int
    timestamp: str
    phase: str
    day: int
    event_type: str
    actor_id: str | None
    public_payload: dict[str, Any] = field(default_factory=dict)
    private_payload: dict[str, Any] = field(default_factory=dict)
    telemetry: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EventLog:
    """Append-only event log for deterministic replay and broadcast."""

    def __init__(self, match_id: str, game_name: str, seed: int) -> None:
        self.match_id = match_id
        self.game_name = game_name
        self.seed = seed
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.events: list[MatchEvent] = []
        self.metadata: dict[str, Any] = {}

    def append(
        self,
        *,
        phase: str,
        day: int,
        event_type: str,
        actor_id: str | None = None,
        public_payload: dict[str, Any] | None = None,
        private_payload: dict[str, Any] | None = None,
        telemetry: dict[str, Any] | None = None,
    ) -> MatchEvent:
        event = MatchEvent(
            seq=len(self.events),
            timestamp=datetime.now(timezone.utc).isoformat(),
            phase=phase,
            day=day,
            event_type=event_type,
            actor_id=actor_id,
            public_payload=public_payload or {},
            private_payload=private_payload or {},
            telemetry=telemetry or {},
        )
        self.events.append(event)
        return event

    def to_dict(self) -> dict[str, Any]:
        top_players = self.metadata.get("players", [])
        roles_map = self.metadata.get("roles") or {
            p["agent_id"]: p["role"] for p in top_players if "agent_id" in p and "role" in p
        }
        return {
            "schema_version": "2.0",
            "match_id": self.match_id,
            "game": self.game_name,
            "seed": self.seed,
            "days_played": int(self.metadata.get("days_played", 1)),
            "winner": self.metadata.get("winner"),
            "winner_ja": self.metadata.get("winner_ja"),
            "created_at": self.created_at,
            "players": top_players,
            "roles": roles_map,
            "metadata": self.metadata,
            "events": [e.to_dict() for e in self.events],
        }


class BaseGame(ABC):
    """Abstract interface every AGL game module implements."""

    game_name: str

    @abstractmethod
    def run(self, agents: list[Any], seed: int) -> EventLog:
        """Execute a complete match and return the immutable EventLog."""
