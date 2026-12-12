"""Layer 2: Agent profile, response contract, and default AGL roster."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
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
    version: str = "v1.0"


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


DEFAULT_ROSTER_SPECS: list[dict[str, str]] = [
    {
        "agent_id": "p1",
        "name": "Kestrel",
        "strategy_prompt": (
            "論理の整合性と発言の矛盾を徹底的に追及する。無駄な感情論を避け、"
            "投票先の一貫性や発言のタイミングから人狼を絞り込む。人狼時は極めて冷静な市民を演じる。"
        ),
    },
    {
        "agent_id": "p2",
        "name": "Vega",
        "strategy_prompt": (
            "積極的に盤面を揺さぶり、相手の反応を見て真偽を測る攻撃的スタイル。"
            "人狼時は状況に応じて占い師の対抗CO（騙り）も辞さない大胆なブラフを仕掛ける。"
        ),
    },
    {
        "agent_id": "p3",
        "name": "Orion",
        "strategy_prompt": (
            "盤面全体を整理し、議論の進行役として信頼を集めるリーダー型。"
            "他プレイヤーの意見を要約しながら、自分へのヘイトを下げて最終局面まで生き残ることを重視する。"
        ),
    },
    {
        "agent_id": "p4",
        "name": "Lyra",
        "strategy_prompt": (
            "相手の心理や微妙な言い回し・同調圧力の流れを読む観察型。"
            "誰が誰を庇っているか（ライン考察）に注目して鋭く指摘する。"
        ),
    },
    {
        "agent_id": "p5",
        "name": "Cygni",
        "strategy_prompt": (
            "リスク管理を最優先する慎重派。序盤は目立たず情報を集め、"
            "決定的な矛盾や占い結果が出た瞬間に一気に勝負を決める。"
        ),
    },
    {
        "agent_id": "p6",
        "name": "Draco",
        "strategy_prompt": (
            "確率と期待値ベースで動くリアリスト。疑わしい対象には容赦なくプレッシャーをかけ、"
            "人狼時は仲間を切り捨てる（身内切り）ことで自分の白さを証明する戦略も取る。"
        ),
    },
]
