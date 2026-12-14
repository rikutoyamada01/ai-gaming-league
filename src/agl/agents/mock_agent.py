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
        if tool.name == "poker_action":
            return self._act_poker(observation, tool, t0)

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

    def _act_poker(
        self,
        observation: dict[str, Any],
        tool: ToolSpec,
        t0: float,
    ) -> AgentResponse:
        me = observation["you"]
        legal = list(
            observation.get("legal_actions")
            or tool.parameters["properties"]["action"]["enum"]
        )
        strength = float(me.get("hand_strength", 0.45))
        pot_odds = float(me.get("pot_odds", 0.0))
        to_call = int(me.get("to_call", 0))
        stack = int(me.get("stack", 0))
        committed = int(me.get("committed", 0))
        pot = int(observation.get("pot", 0))
        current_bet = int(observation.get("current_bet", 0))
        min_raise = int(observation.get("min_raise_to", 0))
        max_raise = int(observation.get("max_raise_to", committed + stack))
        street = str(observation.get("street", "PREFLOP"))
        hand_rank = str(me.get("hand_rank_ja", "") or "ハンド")
        bb = int(observation.get("blinds", {}).get("big_blind", 200))

        # Slight persona-driven aggression offset
        agg = max(-0.08, min(0.12, (self.profile.temperature - 0.78) * 0.6))
        eff = strength + agg + self._rng.uniform(-0.07, 0.07)

        def _sized_bet(pot_frac: float) -> int:
            raw = max(current_bet, committed) + int(max(pot, bb * 2) * pot_frac)
            rounded = int(round(raw / 50.0) * 50)
            return max(min_raise, min(rounded, max_raise))

        action = legal[0]
        amount = 0
        reasoning = ""

        if to_call == 0:
            open_act = "bet" if "bet" in legal else ("raise" if "raise" in legal else None)
            if eff >= 0.76 and (open_act or "all_in" in legal):
                if (
                    "all_in" in legal
                    and street in ("TURN", "RIVER")
                    and (stack <= max(pot * 1.2, bb * 4) or self._rng.random() < 0.28)
                ):
                    action = "all_in"
                    amount = max_raise
                    reasoning = f"{hand_rank}で最大バリューを狙いオールインで勝負を決める。"
                elif open_act:
                    action = open_act
                    amount = _sized_bet(self._rng.uniform(0.55, 0.85))
                    reasoning = f"{hand_rank}の強いレンジで主導権を握りバリューベット。"
                else:
                    action = "all_in"
                    amount = max_raise
                    reasoning = f"{hand_rank}でショートスタックをオールイン投入。"
            elif eff >= 0.54 and open_act and self._rng.random() < 0.65:
                action = open_act
                amount = _sized_bet(self._rng.uniform(0.45, 0.65))
                reasoning = f"{hand_rank}でポットを取りに行く標準的なバリューベット。"
            elif (open_act or "all_in" in legal) and self._rng.random() < (0.20 + max(0.0, agg)):
                if "all_in" in legal and street == "RIVER" and self._rng.random() < 0.18:
                    action = "all_in"
                    amount = max_raise
                    reasoning = "リバーで相手のチェックレンジへ圧をかけるブラフオールイン。"
                elif open_act:
                    action = open_act
                    amount = _sized_bet(self._rng.uniform(0.50, 0.75))
                    reasoning = "ボードの主導権を奪うためブラフ・セミブラフで仕掛ける。"
                else:
                    action = "check" if "check" in legal else legal[0]
                    reasoning = "リスクを抑えてチェックで様子を見る。"
            else:
                action = "check" if "check" in legal else legal[0]
                reasoning = f"{hand_rank}のためポットコントロール重視でチェック。"
        else:
            # Facing a bet/raise
            if eff >= 0.78:
                if (
                    "all_in" in legal
                    and (
                        street in ("TURN", "RIVER")
                        or stack <= max(pot * 1.35, bb * 5)
                        or self._rng.random() < 0.30
                    )
                ):
                    action = "all_in"
                    amount = max_raise
                    reasoning = f"{hand_rank}の強ハンドで相手のベットにオールインで返す。"
                elif "raise" in legal and self._rng.random() < 0.72:
                    action = "raise"
                    amount = _sized_bet(self._rng.uniform(0.65, 0.95))
                    reasoning = f"{hand_rank}の優位を活かして強気のレイズで主導権を奪う。"
                elif "call" in legal:
                    action = "call"
                    amount = to_call
                    reasoning = f"{hand_rank}をスロープレイ気味にコールして次ストリートへ。"
                else:
                    action = "all_in" if "all_in" in legal else legal[0]
                    amount = max_raise if action == "all_in" else 0
                    reasoning = f"{hand_rank}でオールインコール。"
            elif eff >= max(pot_odds + 0.07, 0.48):
                if "raise" in legal and eff >= 0.66 and self._rng.random() < 0.35:
                    action = "raise"
                    amount = _sized_bet(self._rng.uniform(0.55, 0.80))
                    reasoning = f"{hand_rank}で相手にプレッシャーをかけるバリュー寄りレイズ。"
                elif "call" in legal:
                    action = "call"
                    amount = to_call
                    reasoning = f"ポットオッズ({pot_odds*100:.0f}%)に見合うため{hand_rank}でコール。"
                elif "all_in" in legal and eff >= pot_odds + 0.04:
                    action = "all_in"
                    amount = max_raise
                    reasoning = f"オッズと{hand_rank}の勝率からオールインコールを選択。"
                else:
                    action = "fold" if "fold" in legal else legal[0]
                    reasoning = "リスク対比で分が悪くフォールド。"
            elif (
                "call" in legal
                and eff >= pot_odds - 0.03
                and to_call <= max(int(pot * 0.75), bb * 2)
            ):
                action = "call"
                amount = to_call
                reasoning = f"オッズが許容範囲内のため{hand_rank}でディフェンスコール。"
            elif self._rng.random() < (0.09 + max(0.0, agg * 0.5)):
                if "raise" in legal and max_raise > min_raise:
                    action = "raise"
                    amount = _sized_bet(self._rng.uniform(0.50, 0.75))
                    reasoning = "相手の継続ベットを降ろすカウンターブラフのレイズ。"
                elif "all_in" in legal and street == "RIVER" and self._rng.random() < 0.25:
                    action = "all_in"
                    amount = max_raise
                    reasoning = "リバーで相手のレンジ上限を突く大胆なブラフオールイン。"
                else:
                    action = "fold" if "fold" in legal else legal[0]
                    reasoning = "期待値が見合わず無理をせずフォールド。"
            else:
                action = "fold" if "fold" in legal else legal[0]
                reasoning = f"オッズ({pot_odds*100:.0f}%)に対して厳しく{hand_rank}をフォールド。"

        # Guarantee chosen action is strictly legal
        if action not in legal:
            action = "check" if "check" in legal else ("call" if "call" in legal else legal[0])
            amount = to_call if action == "call" else (max_raise if action == "all_in" else 0)
        if action in ("bet", "raise") and amount >= max_raise and "all_in" in legal:
            action = "all_in"
            amount = max_raise

        args: dict[str, Any] = {"action": action, "reasoning": reasoning}
        if action in ("bet", "raise"):
            args["amount"] = int(max(min_raise, min(amount, max_raise)))
        elif action == "all_in":
            args["amount"] = max_raise
        else:
            args["amount"] = 0

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return AgentResponse(
            tool_name=tool.name,
            action_args=args,
            thought=reasoning,
            telemetry={
                "provider": "mock",
                "model": self.profile.model,
                "latency_ms": latency_ms,
                "tokens": 0,
            },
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
