"""6-player Japanese Short Werewolf (ショート人狼) deterministic game engine.

Roles (6 players):
  - werewolf x 2 (人狼)
  - seer     x 1 (占い師)
  - villager x 3 (市民)

Enhanced spectator drama flow per day:
  - Day 1 starts with a deterministic "Day 0 random white" divine result for the seer.
  - DAY_DISCUSSION (default 3 rounds):
      R1: Opening / Coming-Out (CO) & initial reads
      R2: Cross-examination, rebuttals & alliance/line analysis
      R3: Final arguments before voting
  - DAY_VOTE: Simultaneous secret vote; highest votes exiled (seeded tie-break).
  - LAST_WORDS: The exiled player delivers one final statement before leaving.
  - NIGHT_ACTION: Alive werewolves coordinate via `wolf_attack`; alive seer uses `divine`.
"""

from __future__ import annotations

import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from agl.engine.base import BaseGame, EventLog, ToolSpec


ROLES_6P = ["werewolf", "werewolf", "seer", "villager", "villager", "villager"]

ROLE_LABELS_JA = {
    "werewolf": "人狼",
    "seer": "占い師",
    "villager": "市民",
}

ROUND_GUIDANCE = {
    1: "【第1巡：序盤・CO＆初手主張】占い師のCO・対抗CO（人狼の騙り含む）や、最初の着眼点を明確に打ち出せ。",
    2: "【第2巡：中盤・反論＆追及】第1巡の他者の発言・COの矛盾を名指しで突き、誰と誰が怪しいか（ライン考察）を切り込め。",
    3: "【第3巡：終盤・最終弁論】投票直前。自分が誰に投票するか宣言し、他プレイヤーを説得して票を集めろ。",
}

STANCE_LABELS_JA = {
    "CO_SEER": "占い師CO",
    "ACCUSE": "追及・告発",
    "DEFEND": "弁明・反論",
    "ANALYZE": "盤面整理",
}


@dataclass
class PlayerState:
    agent_id: str
    name: str
    model: str
    role: str
    alive: bool = True


class ShortWerewolfGame(BaseGame):
    """Deterministic 6-player Japanese Short Werewolf kernel."""

    game_name = "short_werewolf"

    def __init__(self, discussion_rounds: int = 3, max_days: int = 4) -> None:
        self.discussion_rounds = discussion_rounds
        self.max_days = max_days

    def run(self, agents: list[Any], seed: int) -> EventLog:
        if len(agents) != 6:
            raise ValueError(f"ShortWerewolfGame requires exactly 6 agents, got {len(agents)}")

        rng = random.Random(seed)
        roles = list(ROLES_6P)
        rng.shuffle(roles)

        match_id = f"agl_werewolf_s{seed}"
        log = EventLog(match_id=match_id, game_name=self.game_name, seed=seed)

        players: dict[str, PlayerState] = {}
        agent_map: dict[str, Any] = {}
        for agent, role in zip(agents, roles):
            ps = PlayerState(
                agent_id=agent.profile.agent_id,
                name=agent.profile.name,
                model=agent.profile.model,
                role=role,
                alive=True,
            )
            players[ps.agent_id] = ps
            agent_map[ps.agent_id] = agent

        player_order = [a.profile.agent_id for a in agents]
        public_history: list[dict[str, Any]] = []
        seer_reports: list[dict[str, Any]] = []
        wolf_chats: list[dict[str, Any]] = []

        log.metadata = {
            "players": [
                {
                    "agent_id": players[pid].agent_id,
                    "name": players[pid].name,
                    "model": players[pid].model,
                    "role": players[pid].role,
                    "role_ja": ROLE_LABELS_JA[players[pid].role],
                }
                for pid in player_order
            ],
            "discussion_rounds": self.discussion_rounds,
        }

        # Day 0 setup: give seer one guaranteed non-werewolf (white) target
        seer_id = next(pid for pid in player_order if players[pid].role == "seer")
        white_candidates = [
            pid for pid in player_order if pid != seer_id and players[pid].role != "werewolf"
        ]
        day0_target = rng.choice(white_candidates)
        day0_report = {
            "day": 0,
            "target_id": day0_target,
            "target_name": players[day0_target].name,
            "result": "white",
            "result_ja": "白（人狼ではない）",
        }
        seer_reports.append(day0_report)

        log.append(
            phase="SETUP",
            day=0,
            event_type="match_start",
            public_payload={
                "players": [
                    {"agent_id": players[pid].agent_id, "name": players[pid].name, "model": players[pid].model}
                    for pid in player_order
                ],
                "rule_summary": (
                    f"6人制ショート人狼（人狼2・占い師1・市民3）。初日白通知あり。"
                    f"昼議論{self.discussion_rounds}巡＋同時投票＋追放者の遺言。"
                ),
            },
            private_payload={
                "roles": {pid: players[pid].role for pid in player_order},
                "day0_divine": day0_report,
            },
        )

        winner: str | None = None
        for day in range(1, self.max_days + 1):
            alive_ids = [pid for pid in player_order if players[pid].alive]
            # Rotate speaking order slightly each day so the same player doesn't always go first
            offset = (day - 1) % len(alive_ids)
            speaking_order = alive_ids[offset:] + alive_ids[:offset]

            # --- DAY DISCUSSION (multi-round) ---
            for rnd in range(1, self.discussion_rounds + 1):
                phase_hint = ROUND_GUIDANCE.get(
                    rnd,
                    f"【第{rnd}巡：議論】具体的な相手を名指しして推理・反論・説得を行え。",
                )
                for pid in speaking_order:
                    other_alive = [oid for oid in alive_ids if oid != pid]
                    tool = ToolSpec(
                        name="speak",
                        description="昼の議論で他プレイヤーに向けて発言し、スタンスと最も怪しい相手を指定する。",
                        parameters={
                            "type": "object",
                            "properties": {
                                "stance": {
                                    "type": "string",
                                    "enum": list(STANCE_LABELS_JA.keys()),
                                    "description": "発言の性質（CO_SEER=占い師CO, ACCUSE=追及, DEFEND=弁明・反論, ANALYZE=盤面整理）",
                                },
                                "message": {
                                    "type": "string",
                                    "description": "公開発言（日本語で80〜180文字。優等生的な『様子見』は禁止。具体的な名前と根拠を述べよ）",
                                },
                                "suspect_id": {
                                    "type": "string",
                                    "enum": other_alive,
                                    "description": "現時点で最も怪しいと思う生存プレイヤーID",
                                },
                            },
                            "required": ["stance", "message", "suspect_id"],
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
                        wolf_chats=wolf_chats,
                    )
                    resp = agent_map[pid].act(obs, [tool])
                    msg = str(resp.action_args.get("message", "発言を整理しています。")).strip()
                    stance = str(resp.action_args.get("stance", "ANALYZE"))
                    if stance not in STANCE_LABELS_JA:
                        stance = "ANALYZE"
                    suspect = resp.action_args.get("suspect_id")
                    if suspect not in other_alive:
                        suspect = rng.choice(other_alive)

                    entry = {
                        "day": day,
                        "round": rnd,
                        "type": "speech",
                        "actor_id": pid,
                        "actor_name": players[pid].name,
                        "stance": stance,
                        "stance_ja": STANCE_LABELS_JA[stance],
                        "message": msg,
                        "suspect_id": suspect,
                        "suspect_name": players[suspect].name,
                    }
                    public_history.append(entry)
                    log.append(
                        phase="DAY_DISCUSSION",
                        day=day,
                        event_type="speak",
                        actor_id=pid,
                        public_payload=entry,
                        private_payload={"thought": resp.thought},
                        telemetry=resp.telemetry,
                    )

            # --- DAY VOTE (simultaneous — executed in parallel for batching engines like vLLM) ---
            votes: dict[str, str] = {}

            def _cast_vote(pid: str) -> tuple[str, Any, list[str]]:
                other_alive = [oid for oid in alive_ids if oid != pid]
                tool = ToolSpec(
                    name="vote",
                    description="処刑（追放）する相手を1人選んで投票する。",
                    parameters={
                        "type": "object",
                        "properties": {
                            "target_id": {
                                "type": "string",
                                "enum": other_alive,
                                "description": "追放したいプレイヤーID",
                            },
                            "reason": {
                                "type": "string",
                                "description": "投票理由（30〜70文字）",
                            },
                        },
                        "required": ["target_id", "reason"],
                    },
                )
                obs = self._build_observation(
                    pid=pid,
                    day=day,
                    phase="DAY_VOTE",
                    phase_hint="投票フェーズ。議論全体を踏まえ、最も追放すべき1人に投票せよ。",
                    players=players,
                    player_order=player_order,
                    public_history=public_history,
                    seer_reports=seer_reports,
                    wolf_chats=wolf_chats,
                )
                return pid, agent_map[pid].act(obs, [tool]), other_alive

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
                    private_payload={"thought": resp.thought},
                    telemetry=resp.telemetry,
                )

            tally = Counter(votes.values())
            max_votes = max(tally.values())
            top_targets = sorted(tid for tid, cnt in tally.items() if cnt == max_votes)
            exiled_id = rng.choice(top_targets)
            players[exiled_id].alive = False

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

            # --- LAST WORDS (追放者の遺言) ---
            lw_tool = ToolSpec(
                name="last_words",
                description="追放が決まった瞬間の最後の遺言を残す（残された生存者へ向けた最後の一言）。",
                parameters={
                    "type": "object",
                    "properties": {
                        "message": {
                            "type": "string",
                            "description": "最後の遺言（50〜120文字。市民なら手がかりを託し、人狼なら最後まで市民を装って撹乱せよ）",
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
                wolf_chats=wolf_chats,
            )
            lw_resp = agent_map[exiled_id].act(lw_obs, [lw_tool])
            lw_msg = str(lw_resp.action_args.get("message", "悔しいですが、残った皆さんは冷静に見極めてください。")).strip()
            lw_entry = {
                "day": day,
                "type": "last_words",
                "actor_id": exiled_id,
                "actor_name": players[exiled_id].name,
                "message": lw_msg,
            }
            public_history.append(lw_entry)
            log.append(
                phase="DAY_RESULT",
                day=day,
                event_type="last_words",
                actor_id=exiled_id,
                public_payload=lw_entry,
                private_payload={"thought": lw_resp.thought},
                telemetry=lw_resp.telemetry,
            )

            winner = self._check_winner(players)
            if winner:
                break

            # --- NIGHT ACTION ---
            alive_ids = [pid for pid in player_order if players[pid].alive]
            alive_wolves = [pid for pid in alive_ids if players[pid].role == "werewolf"]
            non_wolves = [pid for pid in alive_ids if players[pid].role != "werewolf"]

            attack_proposals: list[str] = []
            for wid in alive_wolves:
                tool = ToolSpec(
                    name="wolf_attack",
                    description="仲間の人狼に一言密談し、今夜襲撃する市民陣営プレイヤーを1人選ぶ。",
                    parameters={
                        "type": "object",
                        "properties": {
                            "wolf_message": {
                                "type": "string",
                                "description": "人狼同士の密談メッセージ（40〜90文字）",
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
                obs = self._build_observation(
                    pid=wid,
                    day=day,
                    phase="NIGHT_WOLF",
                    phase_hint="夜の人狼密談。真占い師や議論をリードする厄介な市民を狙って襲撃先を決めよ。",
                    players=players,
                    player_order=player_order,
                    public_history=public_history,
                    seer_reports=seer_reports,
                    wolf_chats=wolf_chats,
                )
                resp = agent_map[wid].act(obs, [tool])
                target = resp.action_args.get("target_id")
                if target not in non_wolves:
                    target = rng.choice(non_wolves)
                wmsg = str(resp.action_args.get("wolf_message", "")).strip()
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
                    private_payload={**chat_rec, "thought": resp.thought},
                    telemetry=resp.telemetry,
                )

            attacked_id = attack_proposals[-1] if attack_proposals else rng.choice(non_wolves)

            if players[seer_id].alive:
                divine_candidates = [pid for pid in alive_ids if pid != seer_id]
                tool = ToolSpec(
                    name="divine",
                    description="生存している他プレイヤーを1人占い、人狼（黒）か人間（白）かを知る。",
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
                obs = self._build_observation(
                    pid=seer_id,
                    day=day,
                    phase="NIGHT_SEER",
                    phase_hint="夜の占い。まだ占っていない生存者の中から、最も黒濃厚な相手を占え。",
                    players=players,
                    player_order=player_order,
                    public_history=public_history,
                    seer_reports=seer_reports,
                    wolf_chats=wolf_chats,
                )
                resp = agent_map[seer_id].act(obs, [tool])
                dtarget = resp.action_args.get("target_id")
                if dtarget not in divine_candidates:
                    dtarget = rng.choice(divine_candidates)
                is_wolf = players[dtarget].role == "werewolf"
                dreport = {
                    "day": day,
                    "target_id": dtarget,
                    "target_name": players[dtarget].name,
                    "result": "black" if is_wolf else "white",
                    "result_ja": "黒（人狼）" if is_wolf else "白（人狼ではない）",
                }
                seer_reports.append(dreport)
                log.append(
                    phase="NIGHT_ACTION",
                    day=day,
                    event_type="divine",
                    actor_id=seer_id,
                    public_payload={},
                    private_payload={**dreport, "thought": resp.thought},
                    telemetry=resp.telemetry,
                )

            players[attacked_id].alive = False
            attack_entry = {
                "day": day,
                "type": "night_victim",
                "victim_id": attacked_id,
                "victim_name": players[attacked_id].name,
            }
            public_history.append(attack_entry)
            log.append(
                phase="NIGHT_RESULT",
                day=day,
                event_type="night_victim",
                actor_id=None,
                public_payload=attack_entry,
                private_payload={"victim_role": players[attacked_id].role},
            )

            winner = self._check_winner(players)
            if winner:
                break

        if winner is None:
            winner = "werewolf"

        log.metadata["winner"] = winner
        log.metadata["winner_ja"] = "市民陣営" if winner == "village" else "人狼陣営"
        log.append(
            phase="GAME_OVER",
            day=day,
            event_type="match_end",
            public_payload={
                "winner": winner,
                "winner_ja": log.metadata["winner_ja"],
                "survivors": [
                    {"agent_id": pid, "name": players[pid].name, "role": players[pid].role}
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
        villagers = len(alive) - wolves
        if wolves == 0:
            return "village"
        if wolves >= villagers:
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
        wolf_chats: list[dict[str, Any]],
    ) -> dict[str, Any]:
        me = players[pid]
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
            "public_history": public_history[-36:],
        }
        if me.role == "seer":
            obs["private_knowledge"] = {"seer_reports": seer_reports}
        elif me.role == "werewolf":
            allies = [
                {"agent_id": players[oid].agent_id, "name": players[oid].name, "alive": players[oid].alive}
                for oid in player_order
                if players[oid].role == "werewolf" and oid != pid
            ]
            obs["private_knowledge"] = {"werewolf_allies": allies, "wolf_chats": wolf_chats[-10:]}
        else:
            obs["private_knowledge"] = {}
        return obs
