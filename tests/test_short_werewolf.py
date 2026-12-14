"""Unit and integration tests for Short Werewolf engine (`agl.engine.short_werewolf`)."""

from __future__ import annotations

from typing import Any

from agl.agents.base import AgentProfile
from agl.agents.mock_agent import MockAgent
from agl.engine.short_werewolf import ShortWerewolfGame


def _run_werewolf(n_players: int, seed: int) -> dict[str, Any]:
    profiles = [
        AgentProfile(
            agent_id=f"w{i}",
            name=f"WolfPlayer{i}",
            model="mock",
            strategy_prompt="Deduce carefully.",
        )
        for i in range(n_players)
    ]
    agents = [MockAgent(p, seed=200 + i) for i, p in enumerate(profiles)]
    game = ShortWerewolfGame(discussion_rounds=1, max_days=4, match_id=f"test_ww_{n_players}p")
    return game.run(agents, seed=seed).to_dict()


def test_short_werewolf_deterministic_replay() -> None:
    """Same seed must produce identical event types, actors, and winner."""
    run_a = _run_werewolf(6, seed=3030)
    run_b = _run_werewolf(6, seed=3030)

    assert run_a["winner"] == run_b["winner"]
    assert run_a["roles"] == run_b["roles"]
    assert len(run_a["events"]) == len(run_b["events"])
    assert [e["event_type"] for e in run_a["events"]] == [e["event_type"] for e in run_b["events"]]
    assert [e["actor_id"] for e in run_a["events"]] == [e["actor_id"] for e in run_b["events"]]


def test_short_werewolf_event_log_structure() -> None:
    """Generated EventLog must satisfy lifecycle, player registry, and utterance invariants."""
    data = _run_werewolf(7, seed=42)

    assert data["match_id"] == "test_ww_7p"
    assert data["game"] == "short_werewolf"
    assert data["winner"] in {"village", "werewolf"}

    players = (data.get("metadata") or {}).get("players") or []
    assert len(players) == 7
    player_ids = {p["agent_id"] for p in players}
    assert len(player_ids) == 7

    events = data["events"]
    event_types = [e["event_type"] for e in events]
    assert event_types[0] == "match_start"
    assert event_types[-1] == "match_end"

    for ev in events:
        actor = ev.get("actor_id")
        if actor is not None:
            assert actor in player_ids or actor == "system"

    speaks = [e for e in events if e["event_type"] == "speak"]
    assert len(speaks) > 0
    for sp in speaks:
        msg = (sp.get("public_payload") or {}).get("message", "")
        assert msg.strip(), "Speak event must have non-empty message"


def test_short_werewolf_rejects_invalid_player_count() -> None:
    """ShortWerewolfGame only supports 6, 7, or 8 players."""
    profiles = [
        AgentProfile(agent_id=f"w{i}", name=f"P{i}", model="mock", strategy_prompt="")
        for i in range(5)
    ]
    agents = [MockAgent(p, seed=i) for i, p in enumerate(profiles)]
    game = ShortWerewolfGame(discussion_rounds=1, max_days=3)
    try:
        game.run(agents, seed=1)
    except ValueError:
        return
    raise AssertionError("Expected ValueError for 5 players")
