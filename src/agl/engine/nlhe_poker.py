"""Layer 1: Deterministic No-Limit Texas Hold'em (NLHE) Poker Engine (2-6 players)."""

from __future__ import annotations

import random
from typing import Any

from agl.engine.base import BaseGame, EventLog, ToolSpec

RANKS = "23456789TJQKA"
SUITS = "shdc"
RANK_TO_VAL: dict[str, int] = {r: idx + 2 for idx, r in enumerate(RANKS)}
VAL_TO_RANK: dict[int, str] = {idx + 2: r for idx, r in enumerate(RANKS)}
SUIT_TO_IDX: dict[str, int] = {s: idx for idx, s in enumerate(SUITS)}

# Card integer encoding: card_int = (rank_val - 2) * 4 + suit_idx in [0..51]
CARD_TO_INT: dict[str, int] = {
    f"{r}{s}": r_idx * 4 + s_idx
    for r_idx, r in enumerate(RANKS)
    for s_idx, s in enumerate(SUITS)
}
INT_TO_CARD: list[str] = [
    f"{RANKS[c // 4]}{SUITS[c & 3]}" for c in range(52)
]
FULL_DECK_INTS: tuple[int, ...] = tuple(range(52))

# Precomputed 13-bit rank bitmask tables (bit 0 = rank 2 ... bit 12 = Ace)
_WHEEL_MASK = (1 << 12) | 0b1111
_STRAIGHT_MASKS: tuple[tuple[int, int], ...] = tuple(
    (0b11111 << shift, shift + 6) for shift in range(8, -1, -1)
) + ((_WHEEL_MASK, 5),)

_STRAIGHT_HIGH: list[int] = [0] * 8192
_TOP1_RANK: list[int] = [0] * 8192
_TOP2_PACKED: list[int] = [0] * 8192
_TOP3_PACKED: list[int] = [0] * 8192
_TOP5_PACKED: list[int] = [0] * 8192


def _init_lookup_tables() -> None:
    for mask in range(8192):
        # Highest straight in mask (returns 5..14, or 0 if none)
        sh = 0
        for smask, high_val in _STRAIGHT_MASKS:
            if (mask & smask) == smask:
                sh = high_val
                break
        _STRAIGHT_HIGH[mask] = sh

        # Top ranks descending (rank values 2..14 fit in 4 bits each)
        top: list[int] = []
        for bit in range(12, -1, -1):
            if mask & (1 << bit):
                top.append(bit + 2)
                if len(top) == 5:
                    break
        if top:
            _TOP1_RANK[mask] = top[0]
        if len(top) >= 2:
            _TOP2_PACKED[mask] = (top[0] << 4) | top[1]
        elif top:
            _TOP2_PACKED[mask] = top[0] << 4
        if len(top) >= 3:
            _TOP3_PACKED[mask] = (top[0] << 8) | (top[1] << 4) | top[2]
        if len(top) >= 5:
            _TOP5_PACKED[mask] = (
                (top[0] << 16)
                | (top[1] << 12)
                | (top[2] << 8)
                | (top[3] << 4)
                | top[4]
            )


_init_lookup_tables()

CATEGORY_NAME_JA: dict[int, str] = {
    0: "ハイカード",
    1: "ワンペア",
    2: "ツーペア",
    3: "スリーカード",
    4: "ストレート",
    5: "フラッシュ",
    6: "フルハウス",
    7: "フォーカード",
    8: "ストレートフラッシュ",
}

POSITION_LABELS: dict[int, list[str]] = {
    2: ["BTN/SB", "BB"],
    3: ["BTN", "SB", "BB"],
    4: ["BTN", "SB", "BB", "UTG"],
    5: ["BTN", "SB", "BB", "UTG", "CO"],
    6: ["BTN", "SB", "BB", "UTG", "HJ", "CO"],
}


def evaluate_cards_int(cards: list[int] | tuple[int, ...]) -> int:
    """Exact fast evaluator for 5 to 7 integer-encoded cards.

    Returns a single comparable integer where higher is strictly better:
      bits 20..23: hand category (0=High Card .. 8=Straight Flush)
      bits  0..19: exact 4-bit tie-breakers from most to least significant.
    """
    s0 = s1 = s2 = s3 = 0
    c0 = c1 = c2 = c3 = 0
    all_mask = 0
    rc = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]

    for card in cards:
        r = card >> 2
        bit = 1 << r
        all_mask |= bit
        rc[r] += 1
        s = card & 3
        if s == 0:
            s0 |= bit
            c0 += 1
        elif s == 1:
            s1 |= bit
            c1 += 1
        elif s == 2:
            s2 |= bit
            c2 += 1
        else:
            s3 |= bit
            c3 += 1

    flush_mask = 0
    if c0 >= 5:
        flush_mask = s0
    elif c1 >= 5:
        flush_mask = s1
    elif c2 >= 5:
        flush_mask = s2
    elif c3 >= 5:
        flush_mask = s3

    if flush_mask:
        sf = _STRAIGHT_HIGH[flush_mask]
        if sf:
            return (8 << 20) | (sf << 16)

    quad = -1
    trip1 = -1
    trip2 = -1
    pair1 = -1
    pair2 = -1

    for r in range(12, -1, -1):
        cnt = rc[r]
        if cnt >= 2:
            if cnt == 4:
                quad = r
            elif cnt == 3:
                if trip1 == -1:
                    trip1 = r
                elif trip2 == -1:
                    trip2 = r
            else:
                if pair1 == -1:
                    pair1 = r
                elif pair2 == -1:
                    pair2 = r

    if quad != -1:
        kicker = _TOP1_RANK[all_mask ^ (1 << quad)]
        return (7 << 20) | ((quad + 2) << 16) | (kicker << 12)

    if trip1 != -1:
        fh_pair = trip2 if trip2 > pair1 else pair1
        if fh_pair != -1:
            return (6 << 20) | ((trip1 + 2) << 16) | ((fh_pair + 2) << 12)

    if flush_mask:
        return (5 << 20) | _TOP5_PACKED[flush_mask]

    st = _STRAIGHT_HIGH[all_mask]
    if st:
        return (4 << 20) | (st << 16)

    if trip1 != -1:
        kickers = _TOP2_PACKED[all_mask ^ (1 << trip1)]
        return (3 << 20) | ((trip1 + 2) << 16) | (kickers << 8)

    if pair2 != -1:
        kicker = _TOP1_RANK[all_mask ^ (1 << pair1) ^ (1 << pair2)]
        return (2 << 20) | ((pair1 + 2) << 16) | ((pair2 + 2) << 12) | (kicker << 8)

    if pair1 != -1:
        kickers = _TOP3_PACKED[all_mask ^ (1 << pair1)]
        return (1 << 20) | ((pair1 + 2) << 16) | (kickers << 4)

    return _TOP5_PACKED[all_mask]


def evaluate_hand(cards: list[str]) -> int:
    """Evaluate 5 to 7 string cards (e.g. ['As', 'Ks', 'Qs', 'Js', 'Ts'])."""
    return evaluate_cards_int([CARD_TO_INT[c] for c in cards])


def _detect_draws(hole_ints: list[int], board_ints: list[int]) -> tuple[bool, bool, bool]:
    """Return (has_flush_draw, has_oesd, has_gutshot) on Flop or Turn."""
    if len(board_ints) not in (3, 4):
        return False, False, False

    combined = hole_ints + board_ints
    hole_suits = {c & 3 for c in hole_ints}
    suit_counts = [0, 0, 0, 0]
    rank_mask = 0
    board_rank_mask = 0

    for c in combined:
        suit_counts[c & 3] += 1
        rank_mask |= 1 << (c >> 2)
    for c in board_ints:
        board_rank_mask |= 1 << (c >> 2)

    # Flush draw: exactly 4 cards of a suit with at least 1 card in hole
    has_flush_draw = any(
        suit_counts[s] == 4 and s in hole_suits for s in range(4)
    )

    # Straight draw: only if not already a straight
    has_oesd = False
    has_gutshot = False
    if _STRAIGHT_HIGH[rank_mask] == 0:
        completing_ranks = 0
        for bit in range(13):
            bmask = 1 << bit
            if rank_mask & bmask:
                continue
            cand_mask = rank_mask | bmask
            if _STRAIGHT_HIGH[cand_mask] > _STRAIGHT_HIGH[board_rank_mask | bmask]:
                completing_ranks += 1
        if completing_ranks >= 2:
            has_oesd = True
        elif completing_ranks == 1:
            has_gutshot = True

    return has_flush_draw, has_oesd, has_gutshot


def describe_hand_ja(hole_cards: list[str], board_cards: list[str]) -> str:
    """Return a concise Japanese made-hand or draw label for HUD & broadcast."""
    if not hole_cards:
        return ""
    hole_ints = [CARD_TO_INT[c] for c in hole_cards]
    board_ints = [CARD_TO_INT[c] for c in board_cards]

    if not board_ints:
        r0, r1 = hole_ints[0] >> 2, hole_ints[1] >> 2
        if r0 == r1:
            return "ポケットペア"
        return "ハイカード"

    score = evaluate_cards_int(hole_ints + board_ints)
    cat = score >> 20
    high = (score >> 16) & 0xF

    if cat == 8 and high == 14:
        return "ロイヤルフラッシュ"
    if cat >= 2:
        return CATEGORY_NAME_JA[cat]

    has_fd, has_oesd, has_gs = _detect_draws(hole_ints, board_ints)
    if cat == 1:
        if has_fd:
            return "ワンペア＋フラッシュドロー"
        return "ワンペア"

    # cat == 0 (High Card)
    if has_fd and (has_oesd or has_gs):
        return "コンボドロー"
    if has_fd:
        return "フラッシュドロー"
    if has_oesd or has_gs:
        return "ストレートドロー"
    return "ハイカード"


def estimate_private_hand_strength(
    hole_cards: list[str],
    board_cards: list[str],
    num_opponents: int,
) -> float:
    """Estimate opponent-agnostic hand strength in [0.05, 0.98] without peeking at villain cards."""
    if len(hole_cards) < 2:
        return 0.0
    h0, h1 = CARD_TO_INT[hole_cards[0]], CARD_TO_INT[hole_cards[1]]
    r0, r1 = (h0 >> 2) + 2, (h1 >> 2) + 2
    hi, lo = (r0, r1) if r0 >= r1 else (r1, r0)
    suited = (h0 & 3) == (h1 & 3)

    if not board_cards:
        # Simplified Chen-style preflop strength normalized to [0.15, 0.95]
        if hi == lo:
            base = 0.56 + ((hi - 2) / 12.0) * 0.39  # 22 ~ 0.56, AA ~ 0.95
        else:
            gap = hi - lo
            base = 0.16 + ((hi - 2) / 12.0) * 0.36 + ((lo - 2) / 12.0) * 0.22
            if suited:
                base += 0.06
            if gap == 1:
                base += 0.05
            elif gap == 2:
                base += 0.02
            elif gap >= 4:
                base -= 0.04
        # Slightly discount multi-way pots
        adj = base - max(0, num_opponents - 1) * 0.035
        return round(max(0.12, min(0.96, adj)), 3)

    hole_ints = [h0, h1]
    board_ints = [CARD_TO_INT[c] for c in board_cards]
    score = evaluate_cards_int(hole_ints + board_ints)
    cat = score >> 20
    primary = (score >> 16) & 0xF

    # Check whether hole cards actually contribute beyond board-only strength
    board_cat = -1
    if len(board_ints) >= 5:
        board_cat = evaluate_cards_int(board_ints) >> 20

    base_by_cat = {
        0: 0.18 + ((hi - 2) / 12.0) * 0.10,
        1: 0.44 + ((primary - 2) / 12.0) * 0.18,
        2: 0.68 + ((primary - 2) / 12.0) * 0.10,
        3: 0.78 + ((primary - 2) / 12.0) * 0.08,
        4: 0.84 + ((primary - 5) / 9.0) * 0.05,
        5: 0.88 + ((primary - 7) / 7.0) * 0.05,
        6: 0.93 + ((primary - 2) / 12.0) * 0.03,
        7: 0.96,
        8: 0.98,
    }
    strength = base_by_cat.get(cat, 0.25)

    # Discount if playing the board on river
    if board_cat == cat and cat >= 1 and len(board_ints) == 5:
        board_score = evaluate_cards_int(board_ints)
        if score == board_score:
            strength *= 0.55

    # Add draw equity value on flop/turn
    if len(board_ints) in (3, 4) and cat <= 1:
        has_fd, has_oesd, has_gs = _detect_draws(hole_ints, board_ints)
        street_mult = 1.0 if len(board_ints) == 3 else 0.55
        if has_fd:
            strength += 0.16 * street_mult
        if has_oesd:
            strength += 0.12 * street_mult
        elif has_gs:
            strength += 0.06 * street_mult

    adj = strength - max(0, num_opponents - 1) * 0.025
    return round(max(0.08, min(0.98, adj)), 3)


def calculate_equities(
    active_hole_cards: dict[str, list[str]],
    all_player_ids: list[str],
    board: list[str],
    dead_cards: set[str],
    seed: int,
    trials: int = 400,
) -> dict[str, float]:
    """Compute broadcast win+tie Equity % for all players (active sum == 100.0, folded == 0.0)."""
    equities: dict[str, float] = {pid: 0.0 for pid in all_player_ids}
    active_ids = [pid for pid in all_player_ids if pid in active_hole_cards]
    if not active_ids:
        return equities
    if len(active_ids) == 1:
        equities[active_ids[0]] = 100.0
        return equities

    hole_ints = {pid: [CARD_TO_INT[c] for c in active_hole_cards[pid]] for pid in active_ids}
    board_ints = [CARD_TO_INT[c] for c in board]
    dead_ints = {CARD_TO_INT[c] for c in dead_cards} | set(board_ints)
    for cards in hole_ints.values():
        dead_ints.update(cards)

    remaining = [c for c in FULL_DECK_INTS if c not in dead_ints]
    cards_needed = 5 - len(board_ints)
    wins = {pid: 0.0 for pid in active_ids}

    if cards_needed == 0:
        # Exact River evaluation
        scores = {pid: evaluate_cards_int(hole_ints[pid] + board_ints) for pid in active_ids}
        best = max(scores.values())
        winners = [pid for pid, sc in scores.items() if sc == best]
        share = 1.0 / len(winners)
        for pid in winners:
            wins[pid] = share
        total_runs = 1.0
    elif cards_needed == 1:
        # Exact Turn enumeration over every remaining river card
        total_runs = float(len(remaining))
        for river_card in remaining:
            full_board = board_ints + [river_card]
            best = -1
            winners: list[str] = []
            for pid in active_ids:
                sc = evaluate_cards_int(hole_ints[pid] + full_board)
                if sc > best:
                    best = sc
                    winners = [pid]
                elif sc == best:
                    winners.append(pid)
            share = 1.0 / len(winners)
            for pid in winners:
                wins[pid] += share
    else:
        # Deterministic local Monte Carlo on Preflop (5 cards) / Flop (2 cards)
        mc_rng = random.Random(seed)
        total_runs = float(trials)
        for _ in range(trials):
            drawn = mc_rng.sample(remaining, cards_needed)
            full_board = board_ints + drawn
            best = -1
            winners = []
            for pid in active_ids:
                sc = evaluate_cards_int(hole_ints[pid] + full_board)
                if sc > best:
                    best = sc
                    winners = [pid]
                elif sc == best:
                    winners.append(pid)
            share = 1.0 / len(winners)
            for pid in winners:
                wins[pid] += share

    raw_pcts = {pid: (wins[pid] / total_runs) * 100.0 for pid in active_ids}
    rounded = {pid: round(max(0.0, min(100.0, raw_pcts[pid])), 1) for pid in active_ids}

    # Normalize rounding residual onto the highest-equity active player so sum == 100.0
    diff = round(100.0 - sum(rounded.values()), 1)
    if abs(diff) > 1e-9:
        top_pid = max(active_ids, key=lambda p: (raw_pcts[p], -all_player_ids.index(p)))
        rounded[top_pid] = round(max(0.0, min(100.0, rounded[top_pid] + diff)), 1)

    for pid, pct in rounded.items():
        equities[pid] = pct
    return equities


def compute_side_pots(
    total_contrib: dict[str, int],
    folded: dict[str, bool],
) -> list[dict[str, Any]]:
    """Decompose total hand contributions into exact main/side pots.

    Returns list of dicts: {"amount": int, "eligible": list[str]}.
    Uncalled excess automatically forms a single-eligible pot returning to that player.
    """
    levels = sorted({amt for amt in total_contrib.values() if amt > 0})
    raw_pots: list[dict[str, Any]] = []
    prev = 0
    for level in levels:
        contributors = [pid for pid, amt in total_contrib.items() if amt >= level]
        layer_amount = (level - prev) * len(contributors)
        eligible = [pid for pid in contributors if not folded.get(pid, False)]
        if not eligible:
            # Edge-case guard: award dead money to remaining non-folded players
            eligible = [pid for pid in total_contrib if not folded.get(pid, False)]
        if layer_amount > 0:
            raw_pots.append({"amount": layer_amount, "eligible": eligible})
        prev = level

    # Merge adjacent layers that share the exact same eligible player set
    merged: list[dict[str, Any]] = []
    for pot in raw_pots:
        if merged and set(merged[-1]["eligible"]) == set(pot["eligible"]):
            merged[-1]["amount"] += pot["amount"]
        else:
            merged.append(pot)
    return merged


class NLHEPokerGame(BaseGame):
    """Deterministic No-Limit Texas Hold'em game kernel (2-6 players)."""

    game_name = "nlhe_poker"

    def __init__(
        self,
        hands: int = 5,
        starting_stack: int = 10000,
        small_blind: int = 100,
        big_blind: int = 200,
        equity_trials: int = 400,
        match_id: str | None = None,
    ) -> None:
        if hands < 1:
            raise ValueError(f"hands must be >= 1, got {hands}")
        if starting_stack <= 0:
            raise ValueError(f"starting_stack must be > 0, got {starting_stack}")
        if small_blind <= 0 or big_blind < small_blind:
            raise ValueError(f"Invalid blinds: SB={small_blind}, BB={big_blind}")
        self.hands = hands
        self.starting_stack = starting_stack
        self.small_blind = small_blind
        self.big_blind = big_blind
        self.equity_trials = equity_trials
        self.match_id = match_id

    def run(self, agents: list[Any], seed: int) -> EventLog:
        if not (2 <= len(agents) <= 6):
            raise ValueError(f"NLHEPokerGame supports 2 to 6 players, got {len(agents)}")

        rng = random.Random(seed)
        match_id = self.match_id or f"nlhe_poker_{len(agents)}p_s{seed}"
        event_log = EventLog(match_id=match_id, game_name=self.game_name, seed=seed)

        player_ids = [ag.profile.agent_id for ag in agents]
        agents_by_id = {ag.profile.agent_id: ag for ag in agents}
        stacks: dict[str, int] = {pid: self.starting_stack for pid in player_ids}
        hands_won: dict[str, int] = {pid: 0 for pid in player_ids}
        initial_total_chips = self.starting_stack * len(player_ids)

        button_pos = 0  # index into player_ids
        hand_summaries: list[dict[str, Any]] = []
        hands_played = 0

        for hand_idx in range(self.hands):
            alive_indices = [i for i, pid in enumerate(player_ids) if stacks[pid] > 0]
            if len(alive_indices) < 2:
                break

            hands_played += 1
            hand_number = hand_idx + 1

            # Determine dealer button seat among players with chips
            if hand_idx > 0:
                button_pos = self._next_alive_index(button_pos, player_ids, stacks)
            elif stacks[player_ids[button_pos]] <= 0:
                button_pos = self._next_alive_index(button_pos, player_ids, stacks)

            # Build clockwise seat order starting from dealer (BTN)
            hand_seats: list[str] = []
            for offset in range(len(player_ids)):
                idx = (button_pos + offset) % len(player_ids)
                pid = player_ids[idx]
                if stacks[pid] > 0:
                    hand_seats.append(pid)

            summary = self._play_single_hand(
                hand_idx=hand_idx,
                hand_number=hand_number,
                hand_seats=hand_seats,
                player_ids=player_ids,
                agents_by_id=agents_by_id,
                stacks=stacks,
                hands_won=hands_won,
                initial_total_chips=initial_total_chips,
                rng=rng,
                seed=seed,
                event_log=event_log,
            )
            hand_summaries.append(summary)

            # Hard conservation check after every hand
            assert sum(stacks.values()) == initial_total_chips, (
                f"Chip conservation violated after hand {hand_number}: "
                f"{sum(stacks.values())} != {initial_total_chips}"
            )

        # Determine overall match winner (largest final stack, seat-order tiebreak)
        winner_id = max(player_ids, key=lambda pid: (stacks[pid], -player_ids.index(pid)))
        winner_name = agents_by_id[winner_id].profile.name
        winner_ja = f"{winner_name} 優勝"

        # Choose highlight hand index (0-based)
        if hand_summaries:
            best_summary = max(
                hand_summaries,
                key=lambda s: (s["drama_score"], -s["hand_index"]),
            )
            highlight_hand_index = int(best_summary["hand_index"])
        else:
            highlight_hand_index = 0

        players_meta = [
            {
                "agent_id": pid,
                "name": agents_by_id[pid].profile.name,
                "model": agents_by_id[pid].profile.model,
                "provider": agents_by_id[pid].profile.provider,
                "avatar_color": agents_by_id[pid].profile.avatar_color,
                "persona": agents_by_id[pid].profile.persona,
                "role": "player",
                "starting_stack": self.starting_stack,
                "final_stack": stacks[pid],
                "net_profit": stacks[pid] - self.starting_stack,
                "hands_won": hands_won[pid],
            }
            for pid in player_ids
        ]

        event_log.metadata = {
            "players": players_meta,
            "roles": {pid: "player" for pid in player_ids},
            "blinds": {
                "small_blind": self.small_blind,
                "big_blind": self.big_blind,
            },
            "starting_stack": self.starting_stack,
            "hands_played": hands_played,
            "days_played": hands_played,
            "winner": winner_id,
            "winner_name": winner_name,
            "winner_ja": winner_ja,
            "highlight_hand_index": highlight_hand_index,
            "highlight_hand_number": highlight_hand_index + 1,
            "hand_summaries": hand_summaries,
        }

        zero_bets = {pid: 0 for pid in player_ids}
        final_folded = {pid: stacks[pid] <= 0 for pid in player_ids}
        final_all_in = {pid: False for pid in player_ids}
        final_equities = {
            pid: (100.0 if pid == winner_id else 0.0) for pid in player_ids
        }
        event_log.append(
            phase="MATCH_END",
            day=hands_played,
            event_type="match_end",
            actor_id=winner_id,
            public_payload={
                "hand_number": hands_played,
                "street": "MATCH_END",
                "pot": 0,
                "board": [],
                "stacks": dict(stacks),
                "bets": zero_bets,
                "equities": final_equities,
                "hand_ranks_ja": {pid: "" for pid in player_ids},
                "actor_id": winner_id,
                "action": None,
                "amount": 0,
                "folded": final_folded,
                "all_in": final_all_in,
                "winner": winner_id,
                "winner_name": winner_name,
                "winner_ja": winner_ja,
                "final_stacks": dict(stacks),
                "hands_played": hands_played,
                "highlight_hand_index": highlight_hand_index,
            },
        )
        return event_log

    @staticmethod
    def _next_alive_index(current_idx: int, player_ids: list[str], stacks: dict[str, int]) -> int:
        n = len(player_ids)
        for step in range(1, n + 1):
            cand = (current_idx + step) % n
            if stacks[player_ids[cand]] > 0:
                return cand
        return current_idx

    def _play_single_hand(
        self,
        *,
        hand_idx: int,
        hand_number: int,
        hand_seats: list[str],
        player_ids: list[str],
        agents_by_id: dict[str, Any],
        stacks: dict[str, int],
        hands_won: dict[str, int],
        initial_total_chips: int,
        rng: random.Random,
        seed: int,
        event_log: EventLog,
    ) -> dict[str, Any]:
        num_active = len(hand_seats)
        pos_names = POSITION_LABELS[num_active]
        positions: dict[str, str] = {pid: "OUT" for pid in player_ids}
        for seat_i, pid in enumerate(hand_seats):
            positions[pid] = pos_names[seat_i]

        dealer_id = hand_seats[0]
        if num_active == 2:
            sb_id = hand_seats[0]
            bb_id = hand_seats[1]
        else:
            sb_id = hand_seats[1]
            bb_id = hand_seats[2]

        # Hand state
        deck = [INT_TO_CARD[c] for c in FULL_DECK_INTS]
        rng.shuffle(deck)
        deck_idx = 0

        board: list[str] = []
        hole_cards: dict[str, list[str]] = {}
        folded: dict[str, bool] = {pid: (pid not in hand_seats) for pid in player_ids}
        all_in: dict[str, bool] = {pid: False for pid in player_ids}
        street_bet: dict[str, int] = {pid: 0 for pid in player_ids}
        total_contrib: dict[str, int] = {pid: 0 for pid in player_ids}
        equities: dict[str, float] = {pid: 0.0 for pid in player_ids}
        equal_share = round(100.0 / num_active, 1)
        for pid in hand_seats:
            equities[pid] = equal_share
        eq_diff = round(100.0 - sum(equities.values()), 1)
        if abs(eq_diff) > 1e-9:
            equities[hand_seats[0]] = round(equities[hand_seats[0]] + eq_diff, 1)
        hand_ranks_ja: dict[str, str] = {pid: "" for pid in player_ids}
        hand_actions: list[dict[str, Any]] = []
        pot = 0

        # Drama tracking for highlight selection
        min_eq: dict[str, float] = {}
        max_eq: dict[str, float] = {}
        any_all_in = False

        def _snapshot(
            street: str,
            actor_id: str | None = None,
            action: str | None = None,
            amount: int = 0,
            extra: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            snap: dict[str, Any] = {
                "hand_number": hand_number,
                "street": street,
                "pot": pot,
                "board": list(board),
                "stacks": dict(stacks),
                "bets": dict(street_bet),
                "total_bets": dict(total_contrib),
                "equities": dict(equities),
                "hand_ranks_ja": dict(hand_ranks_ja),
                "actor_id": actor_id,
                "action": action,
                "amount": amount,
                "folded": dict(folded),
                "all_in": dict(all_in),
            }
            if extra:
                snap.update(extra)
            return snap

        def _refresh_equities_and_ranks(street: str, trigger: str, emit_event: bool = True) -> None:
            nonlocal equities, hand_ranks_ja
            active_holes = {
                pid: hole_cards[pid]
                for pid in hand_seats
                if not folded[pid] and pid in hole_cards
            }
            dead = {c for cards in hole_cards.values() for c in cards}
            eq_seed = (
                seed * 1_000_003
                + hand_number * 10_007
                + len(board) * 997
                + len(event_log.events) * 31
            )
            equities = calculate_equities(
                active_hole_cards=active_holes,
                all_player_ids=player_ids,
                board=board,
                dead_cards=dead,
                seed=eq_seed,
                trials=self.equity_trials,
            )
            for pid in player_ids:
                if pid in hole_cards and not folded[pid]:
                    hand_ranks_ja[pid] = describe_hand_ja(hole_cards[pid], board)
                else:
                    hand_ranks_ja[pid] = ""

            for pid in active_holes:
                val = equities[pid]
                if pid not in min_eq or val < min_eq[pid]:
                    min_eq[pid] = val
                if pid not in max_eq or val > max_eq[pid]:
                    max_eq[pid] = val

            if emit_event:
                event_log.append(
                    phase=street,
                    day=hand_number,
                    event_type="equity_update",
                    actor_id=None,
                    public_payload=_snapshot(street, extra={"trigger": trigger}),
                )

        # 1. hand_start
        event_log.append(
            phase="HAND_START",
            day=hand_number,
            event_type="hand_start",
            actor_id=dealer_id,
            public_payload=_snapshot(
                "HAND_START",
                actor_id=dealer_id,
                extra={
                    "dealer_id": dealer_id,
                    "sb_id": sb_id,
                    "bb_id": bb_id,
                    "positions": dict(positions),
                    "blinds": {
                        "small_blind": self.small_blind,
                        "big_blind": self.big_blind,
                    },
                    "active_seats": list(hand_seats),
                },
            ),
        )

        # 2. Post blinds
        sb_posted = min(self.small_blind, stacks[sb_id])
        stacks[sb_id] -= sb_posted
        street_bet[sb_id] += sb_posted
        total_contrib[sb_id] += sb_posted
        pot += sb_posted
        if stacks[sb_id] == 0:
            all_in[sb_id] = True
            any_all_in = True

        bb_posted = min(self.big_blind, stacks[bb_id])
        stacks[bb_id] -= bb_posted
        street_bet[bb_id] += bb_posted
        total_contrib[bb_id] += bb_posted
        pot += bb_posted
        if stacks[bb_id] == 0:
            all_in[bb_id] = True
            any_all_in = True

        assert sum(stacks.values()) + pot == initial_total_chips

        event_log.append(
            phase="PREFLOP",
            day=hand_number,
            event_type="blinds_posted",
            actor_id=None,
            public_payload=_snapshot(
                "PREFLOP",
                amount=sb_posted + bb_posted,
                extra={
                    "sb_id": sb_id,
                    "sb_amount": sb_posted,
                    "bb_id": bb_id,
                    "bb_amount": bb_posted,
                },
            ),
        )

        # 3. Deal hole cards (2 cards per seated player)
        for pid in hand_seats:
            hole_cards[pid] = [deck[deck_idx], deck[deck_idx + 1]]
            deck_idx += 2

        _refresh_equities_and_ranks("PREFLOP", trigger="preflop_deal", emit_event=False)
        event_log.append(
            phase="PREFLOP",
            day=hand_number,
            event_type="deal_hole_cards",
            actor_id=None,
            public_payload=_snapshot(
                "PREFLOP",
                extra={"dealt_players": list(hand_seats)},
            ),
            private_payload={
                "hole_cards": {pid: list(cards) for pid, cards in hole_cards.items()},
            },
        )
        event_log.append(
            phase="PREFLOP",
            day=hand_number,
            event_type="equity_update",
            actor_id=None,
            public_payload=_snapshot("PREFLOP", extra={"trigger": "preflop_deal"}),
        )

        # 4. Street loop: PREFLOP -> FLOP -> TURN -> RIVER
        streets = [("PREFLOP", 0), ("FLOP", 3), ("TURN", 1), ("RIVER", 1)]
        for street_idx, (street_name, deal_count) in enumerate(streets):
            in_hand = [pid for pid in hand_seats if not folded[pid]]
            if len(in_hand) <= 1:
                break

            if deal_count > 0:
                # Reset per-street bets for postflop streets
                for pid in player_ids:
                    street_bet[pid] = 0
                # Burn 1 card (standard casino procedure), deal community cards
                deck_idx += 1
                new_cards = deck[deck_idx : deck_idx + deal_count]
                deck_idx += deal_count
                board.extend(new_cards)

                _refresh_equities_and_ranks(
                    street_name,
                    trigger=f"{street_name.lower()}_deal",
                    emit_event=False,
                )
                event_log.append(
                    phase=street_name,
                    day=hand_number,
                    event_type="deal_community",
                    actor_id=None,
                    public_payload=_snapshot(
                        street_name,
                        extra={"new_cards": list(new_cards)},
                    ),
                )
                event_log.append(
                    phase=street_name,
                    day=hand_number,
                    event_type="equity_update",
                    actor_id=None,
                    public_payload=_snapshot(
                        street_name,
                        extra={"trigger": f"{street_name.lower()}_deal"},
                    ),
                )

            # Determine if any betting can happen on this street
            current_bet = max(street_bet.values())
            last_full_raise = self.big_blind
            can_bet_players = [pid for pid in in_hand if not all_in[pid]]
            needs_call = [pid for pid in can_bet_players if street_bet[pid] < current_bet]
            if len(can_bet_players) == 0 or (len(can_bet_players) == 1 and not needs_call):
                continue

            # Determine starting seat order for this street
            if street_name == "PREFLOP":
                start_seat_idx = 0 if num_active == 2 else (3 % num_active)
            else:
                start_seat_idx = 1 % num_active  # BB in HU (index 1), SB in 3+ (index 1)

            has_acted: set[str] = set()
            cursor = start_seat_idx
            actions_this_street = 0

            while actions_this_street < 60:
                in_hand = [pid for pid in hand_seats if not folded[pid]]
                if len(in_hand) <= 1:
                    break
                can_bet_players = [pid for pid in in_hand if not all_in[pid]]
                needs_call = [pid for pid in can_bet_players if street_bet[pid] < current_bet]
                if len(can_bet_players) == 0 or (len(can_bet_players) == 1 and not needs_call):
                    break

                # Find next player clockwise who still needs to act
                actor_seat_idx: int | None = None
                for offset in range(num_active):
                    cand_idx = (cursor + offset) % num_active
                    cand_pid = hand_seats[cand_idx]
                    if folded[cand_pid] or all_in[cand_pid]:
                        continue
                    if (cand_pid not in has_acted) or (street_bet[cand_pid] < current_bet):
                        actor_seat_idx = cand_idx
                        break

                if actor_seat_idx is None:
                    break

                pid = hand_seats[actor_seat_idx]
                cursor = (actor_seat_idx + 1) % num_active
                actions_this_street += 1

                # Compute legal actions for pid
                p_stack = stacks[pid]
                committed = street_bet[pid]
                max_total_bet = committed + p_stack
                to_call = max(0, current_bet - committed)
                other_can_bet = any(
                    other != pid and not folded[other] and not all_in[other]
                    for other in hand_seats
                )
                can_raise = (pid not in has_acted) and other_can_bet
                min_raise_to = current_bet + last_full_raise

                legal_actions: list[str] = []
                if to_call == 0:
                    legal_actions.append("check")
                    if can_raise:
                        if max_total_bet > min_raise_to:
                            legal_actions.append("bet" if current_bet == 0 else "raise")
                            legal_actions.append("all_in")
                        else:
                            legal_actions.append("all_in")
                else:
                    legal_actions.append("fold")
                    if p_stack <= to_call:
                        legal_actions.append("all_in")
                    else:
                        legal_actions.append("call")
                        if can_raise:
                            if max_total_bet > min_raise_to:
                                legal_actions.append("raise")
                                legal_actions.append("all_in")
                            else:
                                legal_actions.append("all_in")

                # Build observation (strictly no villain hole cards or villain-aware equities)
                num_active_opps = sum(1 for o in hand_seats if o != pid and not folded[o])
                private_strength = estimate_private_hand_strength(
                    hole_cards[pid], board, num_active_opps
                )
                pot_odds = (
                    round(to_call / (pot + to_call), 4)
                    if to_call > 0 and (pot + to_call) > 0
                    else 0.0
                )

                obs: dict[str, Any] = {
                    "game": self.game_name,
                    "match_id": event_log.match_id,
                    "day": hand_number,
                    "hand_number": hand_number,
                    "total_hands": self.hands,
                    "phase": street_name,
                    "street": street_name,
                    "blinds": {
                        "small_blind": self.small_blind,
                        "big_blind": self.big_blind,
                    },
                    "board": list(board),
                    "pot": pot,
                    "current_bet": current_bet,
                    "you": {
                        "agent_id": pid,
                        "name": agents_by_id[pid].profile.name,
                        "role": positions[pid],
                        "position": positions[pid],
                        "hole_cards": list(hole_cards[pid]),
                        "hand_rank_ja": hand_ranks_ja[pid],
                        "hand_strength": private_strength,
                        "stack": p_stack,
                        "committed": committed,
                        "total_committed": total_contrib[pid],
                        "to_call": to_call,
                        "pot_odds": pot_odds,
                    },
                    "legal_actions": list(legal_actions),
                    "min_raise_to": min(min_raise_to, max_total_bet),
                    "max_raise_to": max_total_bet,
                    "players": [
                        {
                            "agent_id": p_id,
                            "name": agents_by_id[p_id].profile.name,
                            "position": positions[p_id],
                            "stack": stacks[p_id],
                            "bet": street_bet[p_id],
                            "folded": folded[p_id],
                            "all_in": all_in[p_id],
                            "active": p_id in hand_seats,
                        }
                        for p_id in player_ids
                    ],
                    "hand_history": list(hand_actions[-12:]),
                }

                tool_spec = ToolSpec(
                    name="poker_action",
                    description="No-Limit Texas Hold'emの現在ターンで合法なアクションを選択する。",
                    parameters={
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": list(legal_actions),
                                "description": f"合法アクション: {', '.join(legal_actions)}",
                            },
                            "amount": {
                                "type": "integer",
                                "description": (
                                    f"bet/raise時のこのストリート合計ベット額"
                                    f"（最小 {min(min_raise_to, max_total_bet)} 〜 最大 {max_total_bet}）。"
                                    "fold/check/call/all_in時は0でよい。"
                                ),
                            },
                            "reasoning": {
                                "type": "string",
                                "description": "内部テレメトリ用の短い判断理由（20〜60文字の日本語）",
                            },
                        },
                        "required": ["action"],
                    },
                )

                response = agents_by_id[pid].act(obs, [tool_spec])
                raw_args = response.action_args or {}
                reasoning = str(raw_args.get("reasoning") or response.thought or "").strip()

                action, amount, added, was_coerced = self._coerce_action(
                    raw_args=raw_args,
                    legal_actions=legal_actions,
                    committed=committed,
                    current_bet=current_bet,
                    to_call=to_call,
                    p_stack=p_stack,
                    min_raise_to=min_raise_to,
                    max_total_bet=max_total_bet,
                )

                pot_before = pot
                to_call_before = to_call

                # Apply validated action
                if action == "fold":
                    folded[pid] = True
                    has_acted.add(pid)
                elif action == "check":
                    has_acted.add(pid)
                elif action == "call":
                    stacks[pid] -= added
                    street_bet[pid] += added
                    total_contrib[pid] += added
                    pot += added
                    if stacks[pid] == 0:
                        all_in[pid] = True
                        any_all_in = True
                    has_acted.add(pid)
                elif action in ("bet", "raise", "all_in"):
                    stacks[pid] -= added
                    street_bet[pid] += added
                    total_contrib[pid] += added
                    pot += added
                    if stacks[pid] == 0:
                        all_in[pid] = True
                        any_all_in = True

                    new_bet = street_bet[pid]
                    if new_bet > current_bet:
                        raise_inc = new_bet - current_bet
                        if current_bet == 0:
                            current_bet = new_bet
                            if raise_inc >= last_full_raise:
                                last_full_raise = raise_inc
                            has_acted = {pid}
                        elif raise_inc >= last_full_raise:
                            # Full raise reopens betting for all other players
                            current_bet = new_bet
                            last_full_raise = raise_inc
                            has_acted = {pid}
                        else:
                            # Incomplete all-in raise: raises current_bet without reopening for players who already acted
                            current_bet = new_bet
                            has_acted.add(pid)
                    else:
                        # All-in call for <= current_bet
                        has_acted.add(pid)

                assert sum(stacks.values()) + pot == initial_total_chips, (
                    f"Chip conservation violated mid-hand {hand_number}: "
                    f"{sum(stacks.values())} + {pot} != {initial_total_chips}"
                )

                hand_actions.append(
                    {
                        "street": street_name,
                        "actor_id": pid,
                        "actor_name": agents_by_id[pid].profile.name,
                        "position": positions[pid],
                        "action": action,
                        "amount": amount,
                        "added": added,
                        "bet_to": street_bet[pid],
                        "pot_after": pot,
                    }
                )

                # Update equities on key actions (fold/all_in/raise/bet)
                is_key_action = action in ("fold", "all_in", "raise", "bet")
                if is_key_action:
                    _refresh_equities_and_ranks(
                        street_name, trigger=f"action_{action}", emit_event=False
                    )

                event_log.append(
                    phase=street_name,
                    day=hand_number,
                    event_type="player_action",
                    actor_id=pid,
                    public_payload=_snapshot(
                        street_name,
                        actor_id=pid,
                        action=action,
                        amount=amount,
                        extra={
                            "added": added,
                            "bet_to": street_bet[pid],
                            "to_call_before": to_call_before,
                            "pot_before": pot_before,
                            "position": positions[pid],
                            "was_coerced": was_coerced,
                        },
                    ),
                    private_payload={
                        "reasoning": reasoning,
                        "thought": response.thought,
                    },
                    telemetry=response.telemetry,
                )

                if is_key_action:
                    event_log.append(
                        phase=street_name,
                        day=hand_number,
                        event_type="equity_update",
                        actor_id=pid,
                        public_payload=_snapshot(
                            street_name,
                            actor_id=pid,
                            action=action,
                            amount=amount,
                            extra={"trigger": f"action_{action}"},
                        ),
                    )

        # 5. Resolution: uncontested win OR Showdown with exact side pots
        in_hand = [pid for pid in hand_seats if not folded[pid]]
        payouts: dict[str, int] = {pid: 0 for pid in player_ids}
        pot_awarded = pot
        side_pots_report: list[dict[str, Any]] = []
        reached_showdown = False
        winning_hand_ja = "フォールド勝ち"

        if len(in_hand) == 1:
            sole_winner = in_hand[0]
            payouts[sole_winner] = pot
            stacks[sole_winner] += pot
            side_pots_report.append(
                {
                    "amount": pot,
                    "eligible": [sole_winner],
                    "winners": [sole_winner],
                }
            )
            equities = {pid: (100.0 if pid == sole_winner else 0.0) for pid in player_ids}
        else:
            reached_showdown = True
            # Ensure 5 board cards exist if everyone went all-in early
            while len(board) < 5:
                deck_idx += 1
                board.append(deck[deck_idx])
                deck_idx += 1

            hand_scores: dict[str, int] = {}
            for pid in in_hand:
                hand_scores[pid] = evaluate_hand(hole_cards[pid] + board)
                hand_ranks_ja[pid] = describe_hand_ja(hole_cards[pid], board)

            _refresh_equities_and_ranks("SHOWDOWN", trigger="showdown", emit_event=False)

            # Clockwise odd-chip priority: first seat left of dealer (hand_seats[1], ..., hand_seats[0])
            odd_chip_order = hand_seats[1:] + hand_seats[:1]
            odd_rank = {pid: idx for idx, pid in enumerate(odd_chip_order)}

            raw_pots = compute_side_pots(total_contrib, folded)
            for p_item in raw_pots:
                eligible = p_item["eligible"]
                amt = p_item["amount"]
                if len(eligible) == 1:
                    pot_winners = list(eligible)
                else:
                    best_sc = max(hand_scores[pid] for pid in eligible)
                    pot_winners = [pid for pid in eligible if hand_scores[pid] == best_sc]
                    pot_winners.sort(key=lambda pid: odd_rank.get(pid, 99))

                share, rem = divmod(amt, len(pot_winners))
                for idx_w, w_pid in enumerate(pot_winners):
                    award = share + (1 if idx_w < rem else 0)
                    payouts[w_pid] += award

                side_pots_report.append(
                    {
                        "amount": amt,
                        "eligible": list(eligible),
                        "winners": list(pot_winners),
                    }
                )

            # Main pot winner's hand label
            main_winners = side_pots_report[0]["winners"] if side_pots_report else in_hand
            winning_hand_ja = hand_ranks_ja.get(main_winners[0], "ショーダウン")

            # Emit showdown BEFORE moving pot chips to stacks so sum(stacks) + pot == initial_total_chips
            assert sum(stacks.values()) + pot == initial_total_chips
            event_log.append(
                phase="SHOWDOWN",
                day=hand_number,
                event_type="showdown",
                actor_id=None,
                public_payload=_snapshot(
                    "SHOWDOWN",
                    extra={
                        "revealed_hands": {pid: list(hole_cards[pid]) for pid in in_hand},
                        "hand_scores": dict(hand_scores),
                        "side_pots": side_pots_report,
                        "payouts": dict(payouts),
                    },
                ),
                private_payload={
                    "hole_cards": {pid: list(cards) for pid, cards in hole_cards.items()},
                },
            )

            # Now award pot chips to winners
            for w_pid, award in payouts.items():
                if award > 0:
                    stacks[w_pid] += award

        # Winners of the hand (anyone with net positive payout, or main-pot winners)
        winners = [pid for pid in player_ids if payouts[pid] > 0]
        if reached_showdown and side_pots_report:
            for w in side_pots_report[0]["winners"]:
                hands_won[w] += 1
        elif len(in_hand) == 1:
            hands_won[in_hand[0]] += 1

        net_deltas = {pid: payouts[pid] - total_contrib[pid] for pid in player_ids}

        # Drama score for highlight hand selection
        max_equity_swing = 0.0
        for pid in hand_seats:
            if pid in max_eq and pid in min_eq:
                swing = max_eq[pid] - min_eq[pid]
                if swing > max_equity_swing:
                    max_equity_swing = swing
        pot_ratio = pot_awarded / max(1, self.starting_stack)
        drama_score = round(
            pot_ratio * 2.0
            + (2.0 if any_all_in else 0.0)
            + (1.0 if reached_showdown else 0.0)
            + (max_equity_swing / 40.0),
            3,
        )

        # Clear table pot & bets for post-hand result snapshot
        pot = 0
        for pid in player_ids:
            street_bet[pid] = 0

        event_log.append(
            phase="HAND_RESULT",
            day=hand_number,
            event_type="hand_result",
            actor_id=winners[0] if winners else None,
            public_payload=_snapshot(
                "HAND_RESULT",
                actor_id=winners[0] if winners else None,
                amount=pot_awarded,
                extra={
                    "winners": winners,
                    "payouts": payouts,
                    "net_deltas": net_deltas,
                    "win_type": "showdown" if reached_showdown else "fold",
                    "winning_hand_ja": winning_hand_ja,
                    "pot_awarded": pot_awarded,
                    "side_pots": side_pots_report,
                    "drama_score": drama_score,
                    "max_equity_swing": round(max_equity_swing, 1),
                    "all_in_occurred": any_all_in,
                },
            ),
            private_payload={
                "hole_cards": {pid: list(cards) for pid, cards in hole_cards.items()},
            },
        )

        return {
            "hand_index": hand_idx,
            "hand_number": hand_number,
            "pot": pot_awarded,
            "all_in": any_all_in,
            "showdown": reached_showdown,
            "max_equity_swing": round(max_equity_swing, 1),
            "drama_score": drama_score,
            "winners": winners,
            "winning_hand_ja": winning_hand_ja,
        }

    @staticmethod
    def _coerce_action(
        *,
        raw_args: dict[str, Any],
        legal_actions: list[str],
        committed: int,
        current_bet: int,
        to_call: int,
        p_stack: int,
        min_raise_to: int,
        max_total_bet: int,
    ) -> tuple[str, int, int, bool]:
        """Validate and gracefully coerce any agent action into a strictly legal NLHE action.

        Returns (action, reported_amount, chips_added, was_coerced).
        """
        raw_action = (
            str(raw_args.get("action", "")).strip().lower().replace("-", "_").replace(" ", "_")
        )
        if raw_action == "allin":
            raw_action = "all_in"

        was_coerced = False
        action = raw_action

        if action not in legal_actions:
            was_coerced = True
            if action == "call" and "all_in" in legal_actions and to_call >= p_stack:
                action = "all_in"
            elif action == "call" and "check" in legal_actions:
                action = "check"
            elif action == "bet" and "raise" in legal_actions:
                action = "raise"
            elif action == "raise" and "bet" in legal_actions:
                action = "bet"
            elif action in ("bet", "raise") and "all_in" in legal_actions:
                action = "all_in"
            elif action == "fold" and "check" in legal_actions:
                action = "check"
            elif "check" in legal_actions:
                action = "check"
            elif "call" in legal_actions:
                action = "call"
            elif "fold" in legal_actions:
                action = "fold"
            else:
                action = legal_actions[0]

        if action in ("fold", "check"):
            return action, 0, 0, was_coerced

        if action == "call":
            added = min(to_call, p_stack)
            return "call", added, added, was_coerced

        if action == "all_in":
            return "all_in", max_total_bet, p_stack, was_coerced

        # action in ("bet", "raise"): amount is total street bet-to
        raw_amt = raw_args.get("amount")
        parsed_amt: int | None = None
        if raw_amt is not None:
            try:
                parsed_amt = int(round(float(raw_amt)))
            except (TypeError, ValueError):
                parsed_amt = None

        eff_min = min(min_raise_to, max_total_bet)
        if parsed_amt is None:
            was_coerced = True
            target_bet = eff_min
        else:
            clamped = max(eff_min, min(parsed_amt, max_total_bet))
            if clamped != parsed_amt:
                was_coerced = True
            target_bet = clamped

        if target_bet >= max_total_bet:
            return "all_in", max_total_bet, p_stack, was_coerced

        added = target_bet - committed
        if added <= 0:
            # Safety fallback
            if "check" in legal_actions:
                return "check", 0, 0, True
            if "call" in legal_actions:
                return "call", min(to_call, p_stack), min(to_call, p_stack), True
            return "all_in", max_total_bet, p_stack, True

        return action, target_bet, added, was_coerced
