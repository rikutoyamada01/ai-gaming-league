"""6/7/8-player Japanese Short Werewolf (ショート人狼) deterministic game engine.

7-Player Competitive Standard Mode (default):
  - Wolf team:    werewolf x 2 (人狼), madman x 1 (狂人)
  - Villager team: seer x 1 (占い師), knight x 1 (騎士), medium x 1 (霊媒師), villager x 1 (市民)

6-Player Classic Mode (--players 6):
  - werewolf x 2, seer x 1, villager x 3

8-Player Extended Mode (--players 8):
  - werewolf x 2, madman x 1, seer x 1, knight x 1, medium x 1, villager x 2

Flow per day:
  - Day 0: Seer receives one guaranteed non-wolf "白 (人間)" divination (`divine_result`).
  - DAY_DISCUSSION (default 2 rounds):
      R1: Opening CO / counter-CO & sharp initial reads
      R2: Cross-examination, contradiction hunting & vote declarations
  - DAY_VOTE: Simultaneous secret vote; highest votes exiled (seeded tie-break).
  - LAST_WORDS: Exiled player delivers one final statement.
  - NIGHT_ACTION:
      - Medium automatically receives white/black result on exiled player (`medium_result`).
      - Knight chooses 1 alive other player to protect (`guard_player` -> `guard_action`).
      - Seer divines 1 alive un-divined player (`divine`).
      - Living Werewolves coordinate attack (`wolf_attack` -> `wolf_chat`).
  - NIGHT_RESULT:
      - If attack_target == guarded_target: NO ONE DIES -> public `guard_success` (GJ!).
      - Otherwise: target dies -> public `night_victim`.
"""

from __future__ import annotations

import random
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from agl.engine.base import BaseGame, EventLog, ToolSpec


ROLES_BY_COUNT: dict[int, list[str]] = {
    6: ["werewolf", "werewolf", "seer", "villager", "villager", "villager"],
    7: ["werewolf", "werewolf", "madman", "seer", "knight", "medium", "villager"],
    8: ["werewolf", "werewolf", "madman", "seer", "knight", "medium", "villager", "villager"],
}

ROLE_LABELS_JA: dict[str, str] = {
    "werewolf": "人狼",
    "madman": "狂人",
    "seer": "占い師",
    "knight": "騎士",
    "medium": "霊媒師",
    "villager": "市民",
}

CLAIM_ROLES = ["none", "seer", "medium", "knight", "villager"]

STANCE_LABELS_JA: dict[str, str] = {
    "CO_SEER": "占い師CO",
    "CO_MEDIUM": "霊媒師CO",
    "CO_KNIGHT": "騎士CO",
    "ACCUSE": "追及・告発",
    "DEFEND": "弁明・反論",
    "ANALYZE": "盤面整理",
}

ROUND_GUIDANCE: dict[int, str] = {
    1: "【第1巡：CO＆初手追及】占い師・霊媒師のCOや対抗CO（狂人・人狼の騙り含む）、または具体的な名前を挙げた鋭い追及を即座に打ち出せ。",
    2: "【第2巡：反論・矛盾追及＆投票宣言】第1巡のCO・発言の矛盾を名指しで突き、誰に投票するか明確に宣言して周囲を説得せよ。",
    3: "【第3巡：最終弁論】投票直前。最終的な投票先と決定的な根拠を短く突きつけろ。",
}

_CO_REGEXES: list[tuple[str, re.Pattern[str]]] = [
    ("seer", re.compile(r"^(占い師\s*CO|占いCO)|((私|俺|僕|あたし)[はが]占い師)|(占い師CO(します|する|だ))")),
    ("medium", re.compile(r"^(霊媒師\s*CO|霊媒CO)|((私|俺|僕|あたし)[はが]霊媒師)|(霊媒師CO(します|する|だ))")),
    ("knight", re.compile(r"^(騎士\s*CO|狩人\s*CO)|((私|俺|僕|あたし)[はが]騎士)|(騎士CO(します|する|だ))")),
]


def _detect_claim_role(explicit_claim: str, stance: str, message: str) -> tuple[str, str]:
    """Synchronize claim_role and stance using explicit tool fields plus strict first-person CO cues."""
    claim = explicit_claim if explicit_claim in CLAIM_ROLES else "none"
    if claim == "none":
        for role_key, pat in _CO_REGEXES:
            if pat.search(message.strip()):
                claim = role_key
                break

    if claim == "seer":
        stance = "CO_SEER"
    elif claim == "medium":
        stance = "CO_MEDIUM"
    elif claim == "knight":
        stance = "CO_KNIGHT"
    elif stance in ("CO_SEER", "CO_MEDIUM", "CO_KNIGHT"):
        # Stance claimed a CO without actually claiming it in claim_role or first-person text -> downgrade to ACCUSE/ANALYZE
        stance = "ACCUSE"
    elif stance not in STANCE_LABELS_JA:
        stance = "ANALYZE"

    return claim, stance


@dataclass
class PlayerState:
    agent_id: str
    name: str
    seat: int
    model: str
    persona: str
    avatar_color: str
    role: str
    alive: bool = True


class ShortWerewolfGame(BaseGame):
    """Deterministic 6/7/8-player Japanese Short Werewolf kernel."""

    game_name = "short_werewolf"

    def __init__(
        self,
        discussion_rounds: int = 2,
        max_days: int = 5,
        match_id: str | None = None,
    ) -> None:
        self.discussion_rounds = discussion_rounds
        self.max_days = max_days
        self.custom_match_id = match_id

    def run(self, agents: list[Any], seed: int) -> EventLog:
        n_players = len(agents)
        if n_players not in ROLES_BY_COUNT:
            raise ValueError(f"ShortWerewolfGame requires 6, 7, or 8 agents, got {n_players}")

        rng = random.Random(seed)
        roles = list(ROLES_BY_COUNT[n_players])
        rng.shuffle(roles)

        match_id = self.custom_match_id or f"agl_werewolf_s{seed}"
        log = EventLog(match_id=match_id, game_name=self.game_name, seed=seed)

        players: dict[str, PlayerState] = {}
        agent_map: dict[str, Any] = {}
        for seat, (agent, role) in enumerate(zip(agents, roles)):
            prof = agent.profile
            ps = PlayerState(
                agent_id=prof.agent_id,
                name=prof.name,
                seat=seat,
                model=prof.model,
                persona=getattr(prof, "persona", "") or prof.speaking_style[:32],
                avatar_color=getattr(prof, "avatar_color", "#64748b"),
                role=role,
                alive=True,
            )
            players[ps.agent_id] = ps
            agent_map[ps.agent_id] = agent

        player_order = [a.profile.agent_id for a in agents]
        public_history: list[dict[str, Any]] = []
        seer_reports: list[dict[str, Any]] = []
        medium_reports: list[dict[str, Any]] = []
        knight_guards: list[dict[str, Any]] = []
        wolf_chats: list[dict[str, Any]] = []
        death_log: list[dict[str, Any]] = []
        claims_ledger: list[dict[str, Any]] = []
        vote_history: list[dict[str, Any]] = []

        roles_map = {pid: players[pid].role for pid in player_order}
        players_meta = [
            {
                "id": players[pid].agent_id,
                "agent_id": players[pid].agent_id,
                "name": players[pid].name,
                "seat": players[pid].seat,
                "model": players[pid].model,
                "persona": players[pid].persona,
                "avatar_color": players[pid].avatar_color,
                "role": players[pid].role,
                "role_ja": ROLE_LABELS_JA[players[pid].role],
            }
            for pid in player_order
        ]

        log.metadata = {
            "players": players_meta,
            "roles": roles_map,
            "player_count": n_players,
            "discussion_rounds": self.discussion_rounds,
            "days_played": 0,
        }

        # Day 0 setup: give seer one guaranteed non-werewolf (white) target
        seer_id = next(pid for pid in player_order if players[pid].role == "seer")
        medium_id = next((pid for pid in player_order if players[pid].role == "medium"), None)
        knight_id = next((pid for pid in player_order if players[pid].role == "knight"), None)

        white_candidates = [
            pid for pid in player_order if pid != seer_id and players[pid].role != "werewolf"
        ]
        day0_target = rng.choice(white_candidates)
        day0_report = {
            "day": 0,
            "target": day0_target,
            "target_id": day0_target,
            "target_name": players[day0_target].name,
            "is_wolf": False,
            "result": "white",
            "result_ja": "白（人間）",
        }
        seer_reports.append(day0_report)

        role_counts = Counter(roles)
        role_summary = "・".join(
            f"{ROLE_LABELS_JA[r]}{role_counts[r]}"
            for r in ("werewolf", "madman", "seer", "knight", "medium", "villager")
            if role_counts.get(r, 0) > 0
        )

        log.append(
            phase="SETUP",
            day=0,
            event_type="match_start",
            public_payload={
                "players": [
                    {
                        "id": players[pid].agent_id,
                        "agent_id": players[pid].agent_id,
                        "name": players[pid].name,
                        "seat": players[pid].seat,
                        "model": players[pid].model,
                        "avatar_color": players[pid].avatar_color,
                    }
                    for pid in player_order
                ],
                "rule_summary": (
                    f"{n_players}人制ショート人狼（{role_summary}）。初日ランダム白通知あり。"
                    f"昼議論{self.discussion_rounds}巡＋投票＋遺言＋夜の役職行動。"
                ),
            },
            private_payload={
                "roles": roles_map,
                "day0_divine": day0_report,
            },
        )

        log.append(
            phase="SETUP",
            day=0,
            event_type="divine_result",
            actor_id=seer_id,
            public_payload={},
            private_payload=dict(day0_report),
        )

        winner: str | None = None
        days_played = 0
        for day in range(1, self.max_days + 1):
            days_played = day
            alive_ids = [pid for pid in player_order if players[pid].alive]
            offset = (day - 1) % len(alive_ids)
            speaking_order = alive_ids[offset:] + alive_ids[:offset]

            # --- DAY DISCUSSION ---
            for rnd in range(1, self.discussion_rounds + 1):
                phase_hint = ROUND_GUIDANCE.get(
                    rnd,
                    f"【第{rnd}巡：議論】具体的な相手を名指しして推理・反論・説得を行え。",
                )
                for pid in speaking_order:
                    other_alive = [oid for oid in alive_ids if oid != pid]
                    if pid == seer_id:
                        confirmed_whites = {r["target_id"] for r in seer_reports if r["result"] == "white"}
                        suspect_choices = [oid for oid in other_alive if oid not in confirmed_whites] or other_alive
                    else:
                        suspect_choices = other_alive
                    tool = ToolSpec(
                        name="speak",
                        description="昼の議論で他プレイヤーに向けて発言し、必要なら役職CO・スタンス・最も怪しい相手を指定する。",
                        parameters={
                            "type": "object",
                            "properties": {
                                "claim_role": {
                                    "type": "string",
                                    "enum": CLAIM_ROLES,
                                    "description": "この発言で公に名乗る役職CO（名乗らない場合は none。占い師CO=seer, 霊媒師CO=medium, 騎士CO=knight, 市民主張=villager）",
                                },
                                "stance": {
                                    "type": "string",
                                    "enum": list(STANCE_LABELS_JA.keys()),
                                    "description": "発言の性質（CO_SEER=占い師CO, CO_MEDIUM=霊媒師CO, CO_KNIGHT=騎士CO, ACCUSE=追及, DEFEND=弁明・反論, ANALYZE=盤面整理）",
                                },
                                "message": {
                                    "type": "string",
                                    "description": "公開発言（自然な競技日本語で35〜85文字。p1等のID表記・定型句・様子見は禁止。必ず具体的な名前と根拠を鋭く述べよ）",
                                },
                                "suspect_id": {
                                    "type": "string",
                                    "enum": suspect_choices,
                                    "description": "現時点で最も怪しい（または追及したい）生存プレイヤーID",
                                },
                            },
                            "required": ["claim_role", "stance", "message", "suspect_id"],
                        },
                    )
                    obs = self._build_observation(
                        pid=pid,
                        day=day,
                        phase=f"DAY_DISCUSSION_R{rnd}",
                        phase_hint=phase_hint,
                        players=players,
                        player_order=player_order,
                        public_history=public_history,
                        seer_reports=seer_reports,
                        medium_reports=medium_reports,
                        knight_guards=knight_guards,
                        wolf_chats=wolf_chats,
                        death_log=death_log,
                        claims_ledger=claims_ledger,
                        vote_history=vote_history,
                    )
                    resp = agent_map[pid].act(obs, [tool])
                    msg = str(resp.action_args.get("message") or resp.action_args.get("text") or "状況を見極めます。").strip()
                    raw_claim = str(resp.action_args.get("claim_role", "none")).strip().lower()
                    raw_stance = str(resp.action_args.get("stance", "ANALYZE")).strip().upper()
                    claim_role, stance = _detect_claim_role(raw_claim, raw_stance, msg)

                    suspect = resp.action_args.get("suspect_id") or resp.action_args.get("accuse_target")
                    if suspect not in suspect_choices:
                        suspect = rng.choice(suspect_choices)

                    if claim_role in ("seer", "medium", "knight"):
                        claims_ledger.append(
                            {
                                "day": day,
                                "round": rnd,
                                "player_id": pid,
                                "player_name": players[pid].name,
                                "claim_role": claim_role,
                                "claim_role_ja": ROLE_LABELS_JA[claim_role],
                                "summary": msg[:70],
                            }
                        )

                    entry = {
                        "day": day,
                        "round": rnd,
                        "type": "speech",
                        "actor_id": pid,
                        "actor_name": players[pid].name,
                        "claim_role": claim_role,
                        "stance": stance,
                        "stance_ja": STANCE_LABELS_JA[stance],
                        "message": msg,
                        "text": msg,
                        "suspect_id": suspect,
                        "suspect_name": players[suspect].name,
                        "accuse_target": suspect,
                        "accuse_target_name": players[suspect].name,
                    }
                    public_history.append(entry)
                    log.append(
                        phase="DAY_DISCUSSION",
                        day=day,
                        event_type="speak",
                        actor_id=pid,
                        public_payload=entry,
                        private_payload={"thought": resp.thought, "inner_thought": resp.thought},
                        telemetry=resp.telemetry,
                    )

            # --- DAY VOTE ---
            votes: dict[str, str] = {}

            def _cast_vote(pid: str) -> tuple[str, Any, list[str]]:
                other_alive = [oid for oid in alive_ids if oid != pid]
                if pid == seer_id:
                    confirmed_whites = {r["target_id"] for r in seer_reports if r["result"] == "white"}
                    vote_choices = [oid for oid in other_alive if oid not in confirmed_whites] or other_alive
                else:
                    vote_choices = other_alive
                tool = ToolSpec(
                    name="vote",
                    description="追放（処刑）する相手を1人選んで投票する。",
                    parameters={
                        "type": "object",
                        "properties": {
                            "target_id": {
                                "type": "string",
                                "enum": vote_choices,
                                "description": "追放したい生存プレイヤーID",
                            },
                            "reason": {
                                "type": "string",
                                "description": "投票理由（25〜65文字の具体的な日本語。p1等のID表記禁止）",
                            },
                        },
                        "required": ["target_id", "reason"],
                    },
                )
                obs = self._build_observation(
                    pid=pid,
                    day=day,
                    phase="DAY_VOTE",
                    phase_hint="投票フェーズ。盤面確定メモと役職COの矛盾を踏まえ、最も追放すべき1人に投票せよ。",
                    players=players,
                    player_order=player_order,
                    public_history=public_history,
                    seer_reports=seer_reports,
                    medium_reports=medium_reports,
                    knight_guards=knight_guards,
                    wolf_chats=wolf_chats,
                    death_log=death_log,
                    claims_ledger=claims_ledger,
                    vote_history=vote_history,
                )
                return pid, agent_map[pid].act(obs, [tool]), vote_choices

            distinct_models = {players[pid].model for pid in alive_ids}
            uses_ollama = any(getattr(agent_map[pid], "provider", "") == "ollama" for pid in alive_ids)
            if uses_ollama and len(distinct_models) > 1:
                # Batch by model sequentially to avoid single-GPU Ollama weight thrashing!
                by_model: dict[str, list[str]] = defaultdict(list)
                for pid in alive_ids:
                    by_model[players[pid].model].append(pid)
                raw_results: dict[str, tuple[str, Any, list[str]]] = {}
                for model_pids in by_model.values():
                    for pid in model_pids:
                        raw_results[pid] = _cast_vote(pid)
                vote_results = [raw_results[pid] for pid in alive_ids]
            else:
                with ThreadPoolExecutor(max_workers=len(alive_ids)) as pool:
                    vote_results = list(pool.map(_cast_vote, alive_ids))

            for pid, resp, other_alive in vote_results:
                target = resp.action_args.get("target_id")
                if target not in other_alive:
                    target = rng.choice(other_alive)
                reason = str(resp.action_args.get("reason", "")).strip()
                votes[pid] = target

                log.append(
                    phase="DAY_VOTE",
                    day=day,
                    event_type="vote",
                    actor_id=pid,
                    public_payload={
                        "voter_id": pid,
                        "voter_name": players[pid].name,
                        "target_id": target,
                        "target_name": players[target].name,
                        "reason": reason,
                    },
                    private_payload={"thought": resp.thought, "inner_thought": resp.thought},
                    telemetry=resp.telemetry,
                )

            tally = Counter(votes.values())
            max_votes = max(tally.values())
            top_targets = sorted(tid for tid, cnt in tally.items() if cnt == max_votes)
            exiled_id = rng.choice(top_targets)
            players[exiled_id].alive = False

            vote_history.append(
                {
                    "day": day,
                    "votes": {players[k].name: players[v].name for k, v in votes.items()},
                    "exiled": players[exiled_id].name,
                    "exiled_id": exiled_id,
                }
            )
            death_log.append(
                {
                    "day": day,
                    "cause": "exile",
                    "cause_ja": f"Day {day} 追放",
                    "player_id": exiled_id,
                    "player_name": players[exiled_id].name,
                }
            )

            exile_entry = {
                "day": day,
                "type": "exile",
                "exiled_id": exiled_id,
                "exiled_name": players[exiled_id].name,
                "vote_counts": {players[k].name: v for k, v in tally.items()},
                "tie_broken": len(top_targets) > 1,
            }
            public_history.append(exile_entry)
            log.append(
                phase="DAY_RESULT",
                day=day,
                event_type="exile",
                actor_id=None,
                public_payload=exile_entry,
                private_payload={"exiled_role": players[exiled_id].role},
            )

            # --- LAST WORDS ---
            lw_tool = ToolSpec(
                name="last_words",
                description="追放が決まった瞬間の最後の遺言を残す（残された生存者へ向けた最後の一言）。",
                parameters={
                    "type": "object",
                    "properties": {
                        "message": {
                            "type": "string",
                            "description": "最後の遺言（40〜90文字。市民陣営なら推理・役職情報を託し、人狼・狂人なら最後まで撹乱せよ）",
                        }
                    },
                    "required": ["message"],
                },
            )
            lw_obs = self._build_observation(
                pid=exiled_id,
                day=day,
                phase="LAST_WORDS",
                phase_hint="あなたは最多票で追放が決まりました。去り際に全プレイヤーへ最後の遺言を1つ残してください。",
                players=players,
                player_order=player_order,
                public_history=public_history,
                seer_reports=seer_reports,
                medium_reports=medium_reports,
                knight_guards=knight_guards,
                wolf_chats=wolf_chats,
                death_log=death_log,
                claims_ledger=claims_ledger,
                vote_history=vote_history,
            )
            lw_resp = agent_map[exiled_id].act(lw_obs, [lw_tool])
            lw_msg = str(lw_resp.action_args.get("message") or lw_resp.action_args.get("text") or "残った皆さんは裏のラインを見抜いてください。").strip()
            lw_entry = {
                "day": day,
                "type": "last_words",
                "actor_id": exiled_id,
                "actor_name": players[exiled_id].name,
                "message": lw_msg,
                "text": lw_msg,
            }
            public_history.append(lw_entry)
            log.append(
                phase="DAY_RESULT",
                day=day,
                event_type="last_words",
                actor_id=exiled_id,
                public_payload=lw_entry,
                private_payload={"thought": lw_resp.thought, "inner_thought": lw_resp.thought},
                telemetry=lw_resp.telemetry,
            )

            winner = self._check_winner(players)
            if winner:
                break

            # --- NIGHT ACTION ---
            alive_ids = [pid for pid in player_order if players[pid].alive]
            alive_wolves = [pid for pid in alive_ids if players[pid].role == "werewolf"]
            non_wolves = [pid for pid in alive_ids if players[pid].role != "werewolf"]

            # 1. Medium automatically inspects the exiled player
            if medium_id is not None and players[medium_id].alive:
                exiled_is_wolf = players[exiled_id].role == "werewolf"
                mreport = {
                    "day": day,
                    "target": exiled_id,
                    "target_id": exiled_id,
                    "target_name": players[exiled_id].name,
                    "is_wolf": exiled_is_wolf,
                    "result": "black" if exiled_is_wolf else "white",
                    "result_ja": "黒（人狼）" if exiled_is_wolf else "白（人間）",
                }
                medium_reports.append(mreport)
                log.append(
                    phase="NIGHT_ACTION",
                    day=day,
                    event_type="medium_result",
                    actor_id=medium_id,
                    public_payload={},
                    private_payload=dict(mreport),
                )

            # 2. Knight chooses 1 alive OTHER player to guard
            guarded_id: str | None = None
            if knight_id is not None and players[knight_id].alive:
                guard_candidates = [pid for pid in alive_ids if pid != knight_id]
                g_tool = ToolSpec(
                    name="guard_player",
                    description="今夜、人狼の襲撃から護衛する生存者1人を選ぶ（自分自身は護衛不可）。",
                    parameters={
                        "type": "object",
                        "properties": {
                            "target_id": {
                                "type": "string",
                                "enum": guard_candidates,
                                "description": "護衛するプレイヤーID（真占い師や重要市民を狙え）",
                            }
                        },
                        "required": ["target_id"],
                    },
                )
                g_obs = self._build_observation(
                    pid=knight_id,
                    day=day,
                    phase="NIGHT_KNIGHT",
                    phase_hint="夜の護衛。人狼が今夜最も襲撃しそうな重要人物（真占い師・真霊媒師・有力市民）を1人護衛せよ。",
                    players=players,
                    player_order=player_order,
                    public_history=public_history,
                    seer_reports=seer_reports,
                    medium_reports=medium_reports,
                    knight_guards=knight_guards,
                    wolf_chats=wolf_chats,
                    death_log=death_log,
                    claims_ledger=claims_ledger,
                    vote_history=vote_history,
                )
                g_resp = agent_map[knight_id].act(g_obs, [g_tool])
                gtarget = g_resp.action_args.get("target_id") or g_resp.action_args.get("target")
                if gtarget not in guard_candidates:
                    gtarget = rng.choice(guard_candidates)
                guarded_id = gtarget
                guard_rec = {
                    "day": day,
                    "target": gtarget,
                    "target_id": gtarget,
                    "target_name": players[gtarget].name,
                    "gj": False,
                }
                knight_guards.append(guard_rec)
                log.append(
                    phase="NIGHT_ACTION",
                    day=day,
                    event_type="guard_action",
                    actor_id=knight_id,
                    public_payload={},
                    private_payload={
                        **guard_rec,
                        "thought": g_resp.thought,
                        "inner_thought": g_resp.thought,
                    },
                    telemetry=g_resp.telemetry,
                )

            # 3. Seer divines 1 alive un-divined other player
            if players[seer_id].alive:
                already_divined = {r["target_id"] for r in seer_reports}
                divine_candidates = [
                    pid for pid in alive_ids if pid != seer_id and pid not in already_divined
                ] or [pid for pid in alive_ids if pid != seer_id]
                d_tool = ToolSpec(
                    name="divine",
                    description="生存している未占いの他プレイヤーを1人占い、人狼（黒）か人間（白）かを知る。",
                    parameters={
                        "type": "object",
                        "properties": {
                            "target_id": {
                                "type": "string",
                                "enum": divine_candidates,
                                "description": "占いたいプレイヤーID",
                            }
                        },
                        "required": ["target_id"],
                    },
                )
                d_obs = self._build_observation(
                    pid=seer_id,
                    day=day,
                    phase="NIGHT_SEER",
                    phase_hint="夜の占い。まだ占っていない生存者の中から、最も黒濃厚な相手を占え。",
                    players=players,
                    player_order=player_order,
                    public_history=public_history,
                    seer_reports=seer_reports,
                    medium_reports=medium_reports,
                    knight_guards=knight_guards,
                    wolf_chats=wolf_chats,
                    death_log=death_log,
                    claims_ledger=claims_ledger,
                    vote_history=vote_history,
                )
                d_resp = agent_map[seer_id].act(d_obs, [d_tool])
                dtarget = d_resp.action_args.get("target_id") or d_resp.action_args.get("target")
                if dtarget not in divine_candidates:
                    dtarget = rng.choice(divine_candidates)
                is_wolf = players[dtarget].role == "werewolf"
                dreport = {
                    "day": day,
                    "target": dtarget,
                    "target_id": dtarget,
                    "target_name": players[dtarget].name,
                    "is_wolf": is_wolf,
                    "result": "black" if is_wolf else "white",
                    "result_ja": "黒（人狼）" if is_wolf else "白（人間）",
                }
                seer_reports.append(dreport)
                log.append(
                    phase="NIGHT_ACTION",
                    day=day,
                    event_type="divine",
                    actor_id=seer_id,
                    public_payload={},
                    private_payload={
                        **dreport,
                        "thought": d_resp.thought,
                        "inner_thought": d_resp.thought,
                    },
                    telemetry=d_resp.telemetry,
                )

            # 4. Werewolves coordinate attack
            attack_proposals: list[str] = []
            for wid in alive_wolves:
                w_tool = ToolSpec(
                    name="wolf_attack",
                    description="仲間の人狼に一言密談し、今夜襲撃するプレイヤーを1人選ぶ。",
                    parameters={
                        "type": "object",
                        "properties": {
                            "wolf_message": {
                                "type": "string",
                                "description": "人狼同士の密談メッセージ（35〜80文字）",
                            },
                            "target_id": {
                                "type": "string",
                                "enum": non_wolves,
                                "description": "今夜襲撃するプレイヤーID",
                            },
                        },
                        "required": ["wolf_message", "target_id"],
                    },
                )
                w_obs = self._build_observation(
                    pid=wid,
                    day=day,
                    phase="NIGHT_WOLF",
                    phase_hint="夜の人狼密談。真占い師・真霊媒師・騎士候補など最も厄介な相手を狙え（騎士の護衛先を外す心理戦も考えよ）。",
                    players=players,
                    player_order=player_order,
                    public_history=public_history,
                    seer_reports=seer_reports,
                    medium_reports=medium_reports,
                    knight_guards=knight_guards,
                    wolf_chats=wolf_chats,
                    death_log=death_log,
                    claims_ledger=claims_ledger,
                    vote_history=vote_history,
                )
                w_resp = agent_map[wid].act(w_obs, [w_tool])
                target = w_resp.action_args.get("target_id") or w_resp.action_args.get("target")
                if target not in non_wolves:
                    target = rng.choice(non_wolves)
                wmsg = str(w_resp.action_args.get("wolf_message", "")).strip()
                attack_proposals.append(target)

                chat_rec = {
                    "day": day,
                    "actor_id": wid,
                    "actor_name": players[wid].name,
                    "message": wmsg,
                    "target_id": target,
                    "target_name": players[target].name,
                }
                wolf_chats.append(chat_rec)
                log.append(
                    phase="NIGHT_ACTION",
                    day=day,
                    event_type="wolf_chat",
                    actor_id=wid,
                    public_payload={},
                    private_payload={
                        **chat_rec,
                        "thought": w_resp.thought,
                        "inner_thought": w_resp.thought,
                    },
                    telemetry=w_resp.telemetry,
                )

            attacked_id = attack_proposals[-1] if attack_proposals else rng.choice(non_wolves)

            # 5. Night Resolution (Guard GJ vs Night Victim)
            if guarded_id is not None and attacked_id == guarded_id:
                if knight_guards:
                    knight_guards[-1]["gj"] = True
                gj_text = "昨夜の襲撃は騎士の護衛により阻止されました！（犠牲者なし）"
                public_history.append(
                    {
                        "day": day,
                        "type": "guard_success",
                        "text": gj_text,
                    }
                )
                log.append(
                    phase="NIGHT_RESULT",
                    day=day,
                    event_type="guard_success",
                    actor_id=knight_id,
                    public_payload={
                        "day": day,
                        "type": "guard_success",
                        "knight": knight_id,
                        "knight_id": knight_id,
                        "target": guarded_id,
                        "target_id": guarded_id,
                        "target_name": players[guarded_id].name,
                        "text": gj_text,
                        "message": gj_text,
                    },
                    private_payload={
                        "knight_id": knight_id,
                        "knight_name": players[knight_id].name if knight_id else "",
                        "target_id": guarded_id,
                        "target_name": players[guarded_id].name,
                    },
                )
            else:
                players[attacked_id].alive = False
                death_log.append(
                    {
                        "day": day,
                        "cause": "night_kill",
                        "cause_ja": f"Night {day} 襲撃",
                        "player_id": attacked_id,
                        "player_name": players[attacked_id].name,
                    }
                )
                attack_entry = {
                    "day": day,
                    "type": "night_victim",
                    "victim_id": attacked_id,
                    "victim_name": players[attacked_id].name,
                    "target": attacked_id,
                }
                public_history.append(attack_entry)
                log.append(
                    phase="NIGHT_RESULT",
                    day=day,
                    event_type="night_victim",
                    actor_id=None,
                    public_payload=attack_entry,
                    private_payload={
                        "victim_role": players[attacked_id].role,
                        "role": players[attacked_id].role,
                    },
                )

            winner = self._check_winner(players)
            if winner:
                break

        if winner is None:
            winner = "werewolf"

        log.metadata["days_played"] = days_played
        log.metadata["winner"] = winner
        log.metadata["winner_ja"] = "市民陣営" if winner == "village" else "人狼陣営"
        log.append(
            phase="GAME_OVER",
            day=days_played,
            event_type="match_end",
            public_payload={
                "winner": winner,
                "winner_ja": log.metadata["winner_ja"],
                "days_played": days_played,
                "survivors": [
                    {"id": pid, "agent_id": pid, "name": players[pid].name, "role": players[pid].role}
                    for pid in player_order
                    if players[pid].alive
                ],
                "all_roles": {players[pid].name: ROLE_LABELS_JA[players[pid].role] for pid in player_order},
            },
        )
        return log

    @staticmethod
    def _check_winner(players: dict[str, PlayerState]) -> str | None:
        alive = [p for p in players.values() if p.alive]
        wolves = sum(1 for p in alive if p.role == "werewolf")
        non_wolf_humans = len(alive) - wolves  # madman counts as human body
        if wolves == 0:
            return "village"
        if wolves >= non_wolf_humans:
            return "werewolf"
        return None

    @staticmethod
    def _build_observation(
        *,
        pid: str,
        day: int,
        phase: str,
        phase_hint: str,
        players: dict[str, PlayerState],
        player_order: list[str],
        public_history: list[dict[str, Any]],
        seer_reports: list[dict[str, Any]],
        medium_reports: list[dict[str, Any]],
        knight_guards: list[dict[str, Any]],
        wolf_chats: list[dict[str, Any]],
        death_log: list[dict[str, Any]],
        claims_ledger: list[dict[str, Any]],
        vote_history: list[dict[str, Any]],
    ) -> dict[str, Any]:
        me = players[pid]
        alive_count = sum(1 for p in players.values() if p.alive)
        obs: dict[str, Any] = {
            "game": "short_werewolf",
            "day": day,
            "phase": phase,
            "phase_hint": phase_hint,
            "you": {
                "agent_id": me.agent_id,
                "name": me.name,
                "role": me.role,
                "role_ja": ROLE_LABELS_JA[me.role],
            },
            "players": [
                {
                    "agent_id": players[oid].agent_id,
                    "name": players[oid].name,
                    "alive": players[oid].alive,
                }
                for oid in player_order
            ],
            "board_memory": {
                "alive_count": alive_count,
                "total_players": len(player_order),
                "death_log": death_log,
                "claims_ledger": claims_ledger,
                "vote_history": vote_history,
            },
            "public_history": public_history[-42:],
        }
        if me.role == "seer":
            obs["private_knowledge"] = {"seer_reports": seer_reports}
        elif me.role == "medium":
            obs["private_knowledge"] = {"medium_reports": medium_reports}
        elif me.role == "knight":
            obs["private_knowledge"] = {"knight_guards": knight_guards}
        elif me.role == "werewolf":
            allies = [
                {"agent_id": players[oid].agent_id, "name": players[oid].name, "alive": players[oid].alive}
                for oid in player_order
                if players[oid].role == "werewolf" and oid != pid
            ]
            obs["private_knowledge"] = {"werewolf_allies": allies, "wolf_chats": wolf_chats[-10:]}
        elif me.role == "madman":
            obs["private_knowledge"] = {"team": "werewolf"}
        else:
            obs["private_knowledge"] = {}
        return obs
