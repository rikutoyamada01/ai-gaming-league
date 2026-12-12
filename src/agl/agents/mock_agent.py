"""Deterministic mock agent for zero-cost local testing and UI verification."""

from __future__ import annotations

import random
import time
from typing import Any

from agl.agents.base import AgentProfile, AgentResponse, BaseAgent
from agl.engine.base import ToolSpec


class MockAgent(BaseAgent):
    """Rule-based Japanese mock agent that exercises all tools cleanly."""

    def __init__(self, profile: AgentProfile, seed: int = 0) -> None:
        super().__init__(profile)
        self._rng = random.Random(seed + hash(profile.agent_id) % 10000)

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
                    f"占い師COします。{latest['target_name']}さんを占った結果は「{latest['result_ja']}」でした。"
                    f"現時点では発言の意図が見えにくい{target_name}さんを注視しています。"
                )
                thought = f"真占い師として情報を公開しつつ、{target_name}の反応を見て黒位置を絞る。"
                stance = "CO_SEER"
            elif role == "werewolf":
                msg = (
                    f"Day {day}の議論を見る限り、{target_name}さんの立ち回りが少し不自然に感じます。"
                    "まずは発言の矛盾点を整理して投票先を決めたいです。"
                )
                thought = f"人狼として自然に見せつつ、市民側の{target_name}にヘイトを誘導する。"
                stance = "ACCUSE"
            else:
                msg = (
                    f"今の発言の流れを整理すると、{target_name}さんが一番リスクが高いと感じます。"
                    "他の人の意見も聞きつつ慎重に見極めたいです。"
                )
                thought = f"情報が少ないので、まず{target_name}に圧をかけて反応を見る。"
                stance = "ANALYZE"

            args = {"stance": stance, "message": msg, "suspect_id": target}

        elif tool.name == "last_words":
            args = {"message": "ここで私を追放するのは村にとって大損です。残った人は必ず裏のラインを見抜いてください。"}
            thought = "最後に一言残して議論の流れを揺さぶる。"

        elif tool.name == "vote":
            candidates = tool.parameters["properties"]["target_id"]["enum"]
            target = self._pick_suspect(role, candidates, priv)
            target_name = players[target]["name"]
            args = {
                "target_id": target,
                "reason": f"議論での根拠が一番薄く、{target_name}をここで精査すべきと判断。",
            }
            thought = f"盤面整理の結果、ここで{target_name}を追放するのが最も勝率が高い。"

        elif tool.name == "wolf_attack":
            candidates = tool.parameters["properties"]["target_id"]["enum"]
            target = self._rng.choice(candidates)
            target_name = players[target]["name"]
            args = {
                "wolf_message": f"明日の議論で厄介になりそうな{target_name}を今夜落とそう。",
                "target_id": target,
            }
            thought = f"占い師候補または議論の主導権を持つ{target_name}を排除する。"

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
