"""Layer 2: Agent profile, response contract, and default AGL roster."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any

from agl.engine.base import ToolSpec


@dataclass(frozen=True)
class AgentProfile:
    """Registered AI competitor definition."""

    agent_id: str
    name: str
    model: str
    strategy_prompt: str
    breeder: str = "AGL Official"
    version: str = "v2.0"
    provider: str = ""
    base_url: str | None = None
    temperature: float = 0.7
    repeat_penalty: float = 1.15
    speaking_style: str = ""
    first_person: str = "私"
    avatar_color: str = "#64748b"
    persona: str = ""


@dataclass
class AgentResponse:
    """Standardized response captured by the runtime/proxy."""

    tool_name: str
    action_args: dict[str, Any]
    thought: str = ""
    telemetry: dict[str, Any] = field(default_factory=dict)


class BaseAgent(ABC):
    """Abstract competitor interface."""

    def __init__(self, profile: AgentProfile) -> None:
        self.profile = profile

    @abstractmethod
    def act(self, observation: dict[str, Any], tools: list[ToolSpec]) -> AgentResponse:
        """Choose a legal tool call given the current game observation."""


DEFAULT_ROSTER_SPECS: list[dict[str, Any]] = [
    {
        "agent_id": "p1",
        "name": "Kestrel",
        "avatar_color": "#eab308",
        "persona": "冷静な論理分析家",
        "first_person": "私",
        "temperature": 0.72,
        "repeat_penalty": 1.08,
        "speaking_style": "冷静で礼儀正しい分析家口調（です・ます調）。感情論を排し、論理の綻びを静かに指摘する。",
        "strategy_prompt": (
            "論理の整合性と発言の矛盾を徹底的に追及する。無駄な感情論を避け、"
            "投票先の一貫性や発言のタイミングから人狼を絞り込む。人狼時は極めて冷静な市民を演じる。"
        ),
    },
    {
        "agent_id": "p2",
        "name": "Vega",
        "avatar_color": "#f43f5e",
        "persona": "挑発的なブラフ使い",
        "first_person": "俺",
        "temperature": 0.90,
        "repeat_penalty": 1.12,
        "speaking_style": "挑発的で鋭い攻めの口調（だ・である調／やや砕けた断定）。相手の反応を引き出すために踏み込んで揺さぶる。",
        "strategy_prompt": (
            "積極的に盤面を揺さぶり、相手の反応を見て真偽を測る攻撃的スタイル。"
            "狂人や人狼時は状況に応じて占い師の対抗CO（騙り）も辞さない大胆なブラフを仕掛ける。"
        ),
    },
    {
        "agent_id": "p3",
        "name": "Orion",
        "avatar_color": "#f59e0b",
        "persona": "盤面をまとめる進行役",
        "first_person": "僕",
        "temperature": 0.76,
        "repeat_penalty": 1.10,
        "speaking_style": "穏やかで落ち着いた進行役口調（です・ます調）。他者の論点を簡潔に整理しつつ、柔らかい言葉で議論を誘導する。",
        "strategy_prompt": (
            "盤面全体を整理し、議論の進行役として信頼を集めるリーダー型。"
            "他プレイヤーのCO関係や投票ラインを整理しながら、自分へのヘイトを下げて最終局面まで生き残ることを重視する。"
        ),
    },
    {
        "agent_id": "p4",
        "name": "Lyra",
        "avatar_color": "#10b981",
        "persona": "ラインを読む皮肉屋の観察者",
        "first_person": "あたし",
        "temperature": 0.86,
        "repeat_penalty": 1.12,
        "speaking_style": "直感と皮肉を交えた鋭い観察者口調（砕けた口語・〜じゃない？／〜だよね）。誰が誰を庇っているかを即座に突く。",
        "strategy_prompt": (
            "相手の心理や微妙な言い回し・同調圧力の流れを読む観察型。"
            "誰が誰を庇っているか（ライン考察）や投票先のズレに注目して鋭く指摘する。"
        ),
    },
    {
        "agent_id": "p5",
        "name": "Cygni",
        "avatar_color": "#06b6d4",
        "persona": "慎重で堅実な実務家",
        "first_person": "私",
        "temperature": 0.68,
        "repeat_penalty": 1.08,
        "speaking_style": "慎重で控えめだが要点を外さない実務家口調（〜と考えます／〜が気になります）。確実な根拠を重視する。",
        "strategy_prompt": (
            "リスク管理を最優先する慎重派。確定事実と役職COの整合性を徹底検証し、"
            "決定的な矛盾や占い・霊媒結果が出た瞬間に一気に勝負を決める。"
        ),
    },
    {
        "agent_id": "p6",
        "name": "Draco",
        "avatar_color": "#8b5cf6",
        "persona": "容赦ない期待値リアリスト",
        "first_person": "俺",
        "temperature": 0.92,
        "repeat_penalty": 1.14,
        "speaking_style": "ぶっきらぼうで容赦ないリアリスト口調（短く断言する〜だ／〜だろ）。確率と損得だけで切り捨てる。",
        "strategy_prompt": (
            "確率と期待値ベースで動くリアリスト。疑わしい対象には容赦なくプレッシャーをかけ、"
            "人狼時は仲間を切り捨てる（身内切り）ことで自分の白さを証明する戦略も取る。"
        ),
    },
    {
        "agent_id": "p7",
        "name": "Sirius",
        "avatar_color": "#0ea5e9",
        "persona": "鋭利な推理を放つ探偵騎士",
        "first_person": "私",
        "temperature": 0.74,
        "repeat_penalty": 1.10,
        "speaking_style": "端正で鋭利な探偵・騎士風の口調（〜だ／〜と断定する）。感情を排し、役職の整合性と護衛価値から即座に急所を突く。",
        "strategy_prompt": (
            "証拠と投票ラインの矛盾から真犯人を追い詰める硬派な探偵型。"
            "役職COのタイミングと発言の裏意図を読み解き、重要な市民役職を守る立ち回りを重視する。"
        ),
    },
    {
        "agent_id": "p8",
        "name": "Altair",
        "avatar_color": "#f97316",
        "persona": "逆転を狙う大胆な勝負師",
        "first_person": "僕",
        "temperature": 0.88,
        "repeat_penalty": 1.12,
        "speaking_style": "軽快で挑発的な勝負師口調（〜じゃないかな／〜に賭けるよ）。常識の裏をかく一手を楽しむ。",
        "strategy_prompt": (
            "相手の思考の死角を突くトリックスター型。投票先の誘導や大胆な仮説提示で"
            "人狼のボロを引き出し、逆に人狼・狂人時は鋭いカウンターCOで盤面を撹乱する。"
        ),
    },
]

# Built-in heterogeneous multi-model preset (27B-32B class LLMs for high-IQ Japanese Werewolf)
MIXED_ROSTER_PRESET: dict[str, dict[str, Any]] = {
    "p1": {"model": "qwen3:30b-a3b"},
    "p2": {"model": "gemma3:27b"},
    "p3": {"model": "qwen2.5:32b"},
    "p4": {"model": "gemma3:27b"},
    "p5": {"model": "qwen3:30b-a3b"},
    "p6": {"model": "qwen2.5:32b"},
    "p7": {"model": "qwen3:30b-a3b"},
    "p8": {"model": "gemma3:27b"},
}


def load_roster_specs(
    roster_path: str | Path | None = None,
    mixed: bool = False,
    num_players: int = 7,
) -> list[dict[str, Any]]:
    """Build the 6/7/8-player roster specs by merging defaults, optional --mixed preset, and optional JSON roster."""
    if num_players not in (6, 7, 8):
        raise ValueError(f"num_players must be 6, 7, or 8, got {num_players}")

    specs: list[dict[str, Any]] = [dict(spec) for spec in DEFAULT_ROSTER_SPECS[:num_players]]

    if mixed:
        for spec in specs:
            preset = MIXED_ROSTER_PRESET.get(spec["agent_id"])
            if preset:
                spec.update(preset)

    if roster_path is not None:
        raw = json.loads(Path(roster_path).read_text(encoding="utf-8"))
        entries = raw.get("players", raw) if isinstance(raw, dict) else raw
        if not isinstance(entries, list):
            raise ValueError("Roster JSON must be a list of player configs or {'players': [...]}.")

        by_id = {spec["agent_id"]: spec for spec in specs}
        by_name = {spec["name"].lower(): spec for spec in specs}
        for idx, entry in enumerate(entries):
            if not isinstance(entry, dict):
                raise ValueError(f"Roster entry at index {idx} must be an object.")
            target = None
            if "agent_id" in entry and entry["agent_id"] in by_id:
                target = by_id[entry["agent_id"]]
            elif "name" in entry and str(entry["name"]).lower() in by_name:
                target = by_name[str(entry["name"]).lower()]
            elif idx < len(specs):
                target = specs[idx]
            if target is not None:
                target.update({k: v for k, v in entry.items() if v is not None})

    return specs
