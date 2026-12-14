"""Unit and integration tests for No-Limit Hold'em Poker engine (`agl.engine.nlhe_poker`)."""

from __future__ import annotations

from typing import Any

from agl.agents.base import AgentProfile, AgentResponse, BaseAgent
from agl.agents.mock_agent import MockAgent
from agl.engine.base import ToolSpec
from agl.engine.nlhe_poker import (
    NLHEPokerGame,
    compute_side_pots,
    describe_hand_ja,
    evaluate_hand,
)


def _make_profiles(count: int) -> list[AgentProfile]:
    return [
        AgentProfile(
            agent_id=f"p{i}",
            name=f"Player{i}",
            model="mock",
            strategy_prompt="Play solid poker.",
        )
        for i in range(count)
    ]


def _assert_chip_conservation_and_equities(match_dict: dict[str, Any], expected_total: int) -> None:
    events = match_dict["events"]
    assert any(e["event_type"] == "hand_start" for e in events)
    assert any(e["event_type"] == "match_end" for e in events)

    valid_actions = {"fold", "check", "call", "bet", "raise", "all_in"}
    for idx, ev in enumerate(events):
        pub = ev.get("public_payload") or {}
        stacks = pub.get("stacks")
        if isinstance(stacks, dict) and stacks:
            pot = int(pub.get("pot", 0))
            total = sum(int(v) for v in stacks.values()) + pot
            assert total == expected_total, (
                f"Chip conservation failed at event #{idx} ({ev['event_type']}): "
                f"stacks+pot={total} != {expected_total}"
            )
            assert all(int(v) >= 0 for v in stacks.values()), f"Negative stack at event #{idx}"

        equities = pub.get("equities")
        if isinstance(equities, dict) and equities:
            vals = [float(v) for v in equities.values()]
            assert all(0.0 <= v <= 100.0 for v in vals), f"Equity out of [0,100] at #{idx}: {equities}"
            assert abs(sum(vals) - 100.0) <= 0.5, f"Equity sum out of tolerance at #{idx}: {sum(vals)}"

        if ev["event_type"] == "player_action":
            assert pub.get("action") in valid_actions, f"Illegal action at #{idx}: {pub.get('action')}"
            assert isinstance(pub.get("amount"), (int, float)) and pub["amount"] >= 0


def test_evaluate_hand_all_10_categories_strictly_ordered() -> None:
    """All 10 poker hand categories (5-of-7) must rank in strict ascending order."""
    hands = [
        ("high_card", ["As", "Kd", "9c", "7h", "4s", "3d", "2c"]),
        ("one_pair", ["As", "Ad", "Kc", "9h", "5s", "3d", "2c"]),
        ("two_pair", ["As", "Ad", "Kc", "Kh", "5s", "3d", "2c"]),
        ("three_of_a_kind", ["As", "Ad", "Ac", "Kh", "9s", "3d", "2c"]),
        ("straight", ["9s", "8d", "7c", "6h", "5s", "2d", "2c"]),
        ("flush", ["As", "Js", "9s", "6s", "3s", "Kd", "2c"]),
        ("full_house", ["Ks", "Kd", "Kc", "Ah", "As", "3d", "2c"]),
        ("four_of_a_kind", ["Qs", "Qd", "Qc", "Qh", "As", "3d", "2c"]),
        ("straight_flush", ["9s", "8s", "7s", "6s", "5s", "Ad", "Kc"]),
        ("royal_flush", ["As", "Ks", "Qs", "Js", "Ts", "2d", "3c"]),
    ]
    scores = [(name, evaluate_hand(cards)) for name, cards in hands]
    for i in range(len(scores) - 1):
        low_name, low_score = scores[i]
        high_name, high_score = scores[i + 1]
        assert low_score < high_score, f"Expected {low_name} ({low_score}) < {high_name} ({high_score})"


def test_evaluate_hand_wheel_straight_and_steel_wheel() -> None:
    """Wheel straight (A-2-3-4-5) and steel wheel must evaluate accurately."""
    wheel = evaluate_hand(["As", "2d", "3c", "4h", "5s", "Kd", "9c"])
    six_high_straight = evaluate_hand(["2d", "3c", "4h", "5s", "6d", "Kd", "9c"])
    trips = evaluate_hand(["As", "Ad", "Ac", "Kh", "Qd", "7c", "2s"])

    assert trips < wheel < six_high_straight
    assert (wheel >> 20) == 4
    assert ((wheel >> 16) & 0xF) == 5

    steel_wheel = evaluate_hand(["As", "2s", "3s", "4s", "5s", "Kd", "Kc"])
    six_high_sf = evaluate_hand(["2s", "3s", "4s", "5s", "6s", "Ad", "Kc"])
    quads = evaluate_hand(["As", "Ad", "Ac", "Ah", "Kd", "Qc", "Js"])

    assert quads < steel_wheel < six_high_sf
    assert (steel_wheel >> 20) == 8
    assert ((steel_wheel >> 16) & 0xF) == 5


def test_evaluate_hand_kicker_tiebreakers_and_board_ties() -> None:
    """Kickers must break ties properly, and identical 5-card best hands must tie."""
    # One pair kicker tie-breaker (A-A-K-Q-9 vs A-A-K-J-9)
    pair_q_kicker = evaluate_hand(["As", "Ad", "Kc", "Qh", "9s", "4d", "2c"])
    pair_j_kicker = evaluate_hand(["As", "Ad", "Kc", "Jh", "9s", "4d", "2c"])
    assert pair_q_kicker > pair_j_kicker

    # Two pair kicker tie-breaker (K-K-Q-Q-A vs K-K-Q-Q-J)
    tp_a = evaluate_hand(["Ks", "Kd", "Qc", "Qh", "As", "3d", "2c"])
    tp_j = evaluate_hand(["Ks", "Kd", "Qc", "Qh", "Js", "3d", "2c"])
    assert tp_a > tp_j

    # Full house: higher trips wins over higher pair
    fh_kings = evaluate_hand(["Ks", "Kd", "Kc", "2h", "2s", "Ad", "Qc"])
    fh_queens = evaluate_hand(["Qs", "Qd", "Qc", "Ah", "As", "3d", "2c"])
    assert fh_kings > fh_queens

    # Board plays (both players share the exact same royal flush on board)
    board = ["As", "Ks", "Qs", "Js", "Ts"]
    assert evaluate_hand(["2d", "3c"] + board) == evaluate_hand(["9h", "8d"] + board)


def test_describe_hand_ja_made_hands_and_draws() -> None:
    """Japanese hand and draw labels must reflect made hands and draws accurately."""
    # Preflop
    assert describe_hand_ja(["As", "Ad"], []) == "ポケットペア"
    assert describe_hand_ja(["As", "Kd"], []) == "ハイカード"

    # Made hands
    assert describe_hand_ja(["As", "Ks"], ["Qs", "Js", "Ts"]) == "ロイヤルフラッシュ"
    assert describe_hand_ja(["9s", "8s"], ["7s", "6s", "5s"]) == "ストレートフラッシュ"
    assert describe_hand_ja(["As", "Ad"], ["Ac", "Ah", "Kd"]) == "フォーカード"
    assert describe_hand_ja(["Ks", "Kd"], ["Kc", "Qh", "Qs"]) == "フルハウス"
    assert describe_hand_ja(["As", "9s"], ["Ks", "6s", "2s"]) == "フラッシュ"
    assert describe_hand_ja(["9s", "8d"], ["7c", "6h", "5s"]) == "ストレート"
    assert describe_hand_ja(["Qs", "Qd"], ["Qc", "7h", "2s"]) == "スリーカード"
    assert describe_hand_ja(["As", "Kd"], ["Ac", "Kh", "2s"]) == "ツーペア"
    assert describe_hand_ja(["As", "Kd"], ["Ac", "7h", "2s"]) == "ワンペア"

    # Draws on flop
    assert describe_hand_ja(["As", "Ks"], ["Ac", "7s", "2s"]) == "ワンペア＋フラッシュドロー"
    assert describe_hand_ja(["9s", "8s"], ["7s", "6s", "2d"]) == "コンボドロー"
    assert describe_hand_ja(["As", "Js"], ["7s", "3s", "2d"]) == "フラッシュドロー"
    assert describe_hand_ja(["9s", "8d"], ["7c", "6h", "2s"]) == "ストレートドロー"
    assert describe_hand_ja(["As", "Kd"], ["9c", "6h", "2s"]) == "ハイカード"


def test_compute_side_pots_multiway_and_split() -> None:
    """compute_side_pots must decompose multi-way all-ins, folds, and uncalled excess."""
    # 3-way all-in: p0=100, p1=300, p2=500 (all active)
    pots = compute_side_pots(
        total_contrib={"p0": 100, "p1": 300, "p2": 500},
        folded={"p0": False, "p1": False, "p2": False},
    )
    assert len(pots) == 3
    assert pots[0]["amount"] == 300 and set(pots[0]["eligible"]) == {"p0", "p1", "p2"}
    assert pots[1]["amount"] == 400 and set(pots[1]["eligible"]) == {"p1", "p2"}
    assert pots[2]["amount"] == 200 and set(pots[2]["eligible"]) == {"p2"}
    assert sum(p["amount"] for p in pots) == 900

    # Folded player dead money merges into eligible pot
    pots_folded = compute_side_pots(
        total_contrib={"p0": 200, "p1": 500, "p2": 500},
        folded={"p0": True, "p1": False, "p2": False},
    )
    assert len(pots_folded) == 1
    assert pots_folded[0]["amount"] == 1200
    assert set(pots_folded[0]["eligible"]) == {"p1", "p2"}


def test_nlhe_poker_full_match_2p_and_6p_invariants() -> None:
    """2-player and 6-player matches must conserve chips and keep equities valid."""
    for n_players, hands, stack in [(2, 4, 2000), (6, 4, 5000)]:
        profiles = _make_profiles(n_players)
        agents = [MockAgent(p, seed=100 + i) for i, p in enumerate(profiles)]
        game = NLHEPokerGame(
            hands=hands,
            starting_stack=stack,
            small_blind=50,
            big_blind=100,
            equity_trials=60,
            match_id=f"test_{n_players}p",
        )
        log = game.run(agents, seed=77 + n_players)
        d = log.to_dict()
        assert d["game"] == "nlhe_poker"
        _assert_chip_conservation_and_equities(d, expected_total=n_players * stack)


def test_nlhe_poker_all_in_boundary_short_stacks() -> None:
    """Short-stack all-in matches (starting stack near blinds) must resolve cleanly."""
    profiles = _make_profiles(3)
    agents = [MockAgent(p, seed=300 + i) for i, p in enumerate(profiles)]
    game = NLHEPokerGame(
        hands=5,
        starting_stack=250,
        small_blind=100,
        big_blind=200,
        equity_trials=50,
        match_id="test_short_stack_allin",
    )
    log = game.run(agents, seed=99)
    d = log.to_dict()
    _assert_chip_conservation_and_equities(d, expected_total=3 * 250)


class _ChaosAgent(BaseAgent):
    """Adversarial agent returning invalid actions, negative amounts, and huge bets."""

    def __init__(self, profile: AgentProfile) -> None:
        super().__init__(profile)
        self._step = 0

    def act(self, observation: dict[str, Any], tools: list[ToolSpec]) -> AgentResponse:
        cases = [
            {"action": "invalid_move", "amount": 500},
            {"action": "raise", "amount": -9999},
            {"action": "bet", "amount": 999_999_999},
            {"action": "check", "amount": -1},
            {"action": "", "amount": "not_a_number"},
            {"action": None, "amount": None},
            {"action": "all_in", "amount": -50},
            {"action": "call", "amount": 10**9},
        ]
        args = dict(cases[self._step % len(cases)])
        self._step += 1
        return AgentResponse(
            tool_name=tools[0].name if tools else "poker_action",
            action_args=args,
            thought="chaos",
        )


def test_nlhe_poker_chaos_agent_coercion_and_chip_conservation() -> None:
    """Illegal actions and out-of-range amounts must be coerced safely without losing chips."""
    profiles = _make_profiles(4)
    agents: list[BaseAgent] = [
        _ChaosAgent(profiles[0]),
        _ChaosAgent(profiles[1]),
        MockAgent(profiles[2], seed=12),
        MockAgent(profiles[3], seed=34),
    ]
    game = NLHEPokerGame(
        hands=4,
        starting_stack=3000,
        small_blind=50,
        big_blind=100,
        equity_trials=50,
        match_id="test_chaos",
    )
    log = game.run(agents, seed=2026)
    d = log.to_dict()
    _assert_chip_conservation_and_equities(d, expected_total=4 * 3000)

    coerced_events = [
        e for e in d["events"]
        if e["event_type"] == "player_action" and (e.get("public_payload") or {}).get("was_coerced")
    ]
    assert len(coerced_events) > 0, "Expected ChaosAgent actions to trigger coercion"


def test_nlhe_poker_deterministic_replay() -> None:
    """Same seed and agents must produce identical event streams and final stacks."""
    def _run() -> dict[str, Any]:
        profiles = _make_profiles(4)
        agents = [MockAgent(p, seed=50 + i) for i, p in enumerate(profiles)]
        game = NLHEPokerGame(
            hands=3,
            starting_stack=4000,
            small_blind=50,
            big_blind=100,
            equity_trials=80,
            match_id="det_poker",
        )
        return game.run(agents, seed=12345).to_dict()

    run_a = _run()
    run_b = _run()

    assert run_a["winner"] == run_b["winner"]
    assert len(run_a["events"]) == len(run_b["events"])
    for ev_a, ev_b in zip(run_a["events"], run_b["events"]):
        assert ev_a["event_type"] == ev_b["event_type"]
        assert ev_a["actor_id"] == ev_b["actor_id"]
        assert ev_a["public_payload"] == ev_b["public_payload"]

    end_a = next(e for e in reversed(run_a["events"]) if e["event_type"] == "match_end")
    end_b = next(e for e in reversed(run_b["events"]) if e["event_type"] == "match_end")
    assert end_a["public_payload"]["final_stacks"] == end_b["public_payload"]["final_stacks"]
