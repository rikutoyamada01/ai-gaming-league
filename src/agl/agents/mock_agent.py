"""Deterministic mock agent for zero-cost local testing and UI verification."""

from __future__ import annotations

import random
import time
from typing import Any

from agl.agents.base import AgentProfile, AgentResponse, BaseAgent
from agl.engine.base import ToolSpec


class MockAgent(BaseAgent):
    """Rule-based Japanese mock agent that exercises all 7-player tools cleanly."""

    def __init__(self, profile: AgentProfile, seed: int = 0) -> None:
        super().__init__(profile)
        self._rng = random.Random(seed + sum(ord(c) for c in profile.agent_id))

    def act(self, observation: dict[str, Any], tools: list[ToolSpec]) -> AgentResponse:
        t0 = time.perf_counter()
        tool = tools[0]
        me = observation["you"]
        role = me["role"]
        day = observation["day"]
        players = {p["agent_id"]: p for p in observation["players"]}
        priv = observation.get("private_knowledge", {})

        if tool.name == "speak":
            candidates = tool.parameters["properties"]["suspect_id"]["enum"]
            target = self._pick_suspect(role, candidates, priv)
            target_name = players[target]["name"]

            if role == "seer" and priv.get("seer_reports"):
                latest = priv["seer_reports"][-1]
                msg = (
                    f"占い師COだ。{latest['target_name']}の占い結果は「{latest['result_ja']}」。"
                    f"今は発言が不自然な{target_name}を最優先で疑う。"
                )
                thought = f"真占い師として確定情報を出し、{target_name}の反応から狼を絞る。"
                stance = "CO_SEER"
                claim_role = "seer"
            elif role == "madman" and day == 1:
                fake_white = self._rng.choice(candidates)
                msg = (
                    f"占い師COする。初日占いで{players[fake_white]['name']}は白だった。"
                    f"対抗を名乗る者より{target_name}の挙動が怪しい。"
                )
                thought = f"狂人として偽占いCOをぶつけ、真占い師を吊り位置に追い込む。"
                stance = "CO_SEER"
                claim_role = "seer"
            elif role == "medium" and priv.get("medium_reports"):
                latest = priv["medium_reports"][-1]
                msg = (
                    f"霊媒師COします。昨日追放の{latest['target_name']}は「{latest['result_ja']}」でした。"
                    f"この結果と矛盾する{target_name}が黒濃厚です。"
                )
                thought = f"霊媒結果を出して占い師の真偽を確定させ、{target_name}を追放する。"
                stance = "CO_MEDIUM"
                claim_role = "medium"
            elif role == "knight" and any(g.get("gj") for g in priv.get("knight_guards", [])):
                gj = next(g for g in reversed(priv["knight_guards"]) if g.get("gj"))
                msg = (
                    f"騎士COします！昨夜{gj['target_name']}を護衛して襲撃を止めました。"
                    f"残る黒筆頭は{target_name}です。"
                )
                thought = f"GJを明かして確定白を取り、{target_name}への投票を一気に固める。"
                stance = "CO_KNIGHT"
                claim_role = "knight"
            elif role == "werewolf":
                msg = (
                    f"Day {day}の流れを見ると、{target_name}の主張には決定的な矛盾がある。"
                    f"ここで{target_name}を精査しないと村が負けるぞ。"
                )
                thought = f"市民のふりをして{target_name}にヘイトを集め、狼の生存ラインを守る。"
                stance = "ACCUSE"
                claim_role = "none"
            else:
                msg = (
                    f"CO状況と投票ラインから見て、{target_name}の立場が一番怪しい。"
                    f"具体的な弁明が出ないなら{target_name}に投票する。"
                )
                thought = f"役職の整合性を崩している{target_name}に圧をかけてボロを引き出す。"
                stance = "ANALYZE"
                claim_role = "none"

            args = {
                "claim_role": claim_role,
                "stance": stance,
                "message": msg,
                "suspect_id": target,
            }

        elif tool.name == "last_words":
            args = {"message": "ここで私を追放するのは大損だ。残った連中は必ず占いラインの矛盾を見抜け。"}
            thought = "最後に一言残して残存プレイヤーの判断を揺さぶる。"

        elif tool.name == "vote":
            candidates = tool.parameters["properties"]["target_id"]["enum"]
            target = self._pick_suspect(role, candidates, priv)
            target_name = players[target]["name"]
            args = {
                "target_id": target,
                "reason": f"COの整合性と発言の矛盾から、{target_name}を今ここで追放すべきと判断。",
            }
            thought = f"盤面計算の結果、ここで{target_name}を落とすのが最も勝率が高い。"

        elif tool.name == "guard_player":
            candidates = tool.parameters["properties"]["target_id"]["enum"]
            claims = observation.get("board_memory", {}).get("claims_ledger", [])
            claimed_alive = [c["player_id"] for c in claims if c["player_id"] in candidates]
            target = claimed_alive[0] if claimed_alive else self._rng.choice(candidates)
            target_name = players[target]["name"]
            args = {"target_id": target}
            thought = f"今夜人狼が最も狙いそうな{target_name}を護衛してGJをもぎ取る。"

        elif tool.name == "wolf_attack":
            candidates = tool.parameters["properties"]["target_id"]["enum"]
            target = self._rng.choice(candidates)
            target_name = players[target]["name"]
            args = {
                "wolf_message": f"明日の議論で厄介になりそうな{target_name}を今夜確実に落とそう。",
                "target_id": target,
            }
            thought = f"真役職または議論主導者である{target_name}を排除して主導権を握る。"

        elif tool.name == "divine":
            candidates = tool.parameters["properties"]["target_id"]["enum"]
            already = {r["target_id"] for r in priv.get("seer_reports", [])}
            fresh = [c for c in candidates if c not in already] or candidates
            target = self._rng.choice(fresh)
            target_name = players[target]["name"]
            args = {"target_id": target}
            thought = f"未占いで怪しい動きをしていた{target_name}の白黒を確定させる。"

        else:
            args = {}
            thought = "デフォルト行動を実行。"

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return AgentResponse(
            tool_name=tool.name,
            action_args=args,
            thought=thought,
            telemetry={"provider": "mock", "model": self.profile.model, "latency_ms": latency_ms, "tokens": 0},
        )

    def _pick_suspect(self, role: str, candidates: list[str], priv: dict[str, Any]) -> str:
        if role == "seer":
            for rep in reversed(priv.get("seer_reports", [])):
                if rep["result"] == "black" and rep["target_id"] in candidates:
                    return rep["target_id"]
            whites = {r["target_id"] for r in priv.get("seer_reports", []) if r["result"] == "white"}
            non_whites = [c for c in candidates if c not in whites]
            return self._rng.choice(non_whites or candidates)
        if role == "werewolf":
            allies = {a["agent_id"] for a in priv.get("werewolf_allies", [])}
            non_allies = [c for c in candidates if c not in allies]
            return self._rng.choice(non_allies or candidates)
        return self._rng.choice(candidates)
