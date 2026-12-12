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
    version: str = "v1.0"
    provider: str = ""
    base_url: str | None = None
    temperature: float = 0.7
    repeat_penalty: float = 1.15
    speaking_style: str = ""
    first_person: str = "私"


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
        "first_person": "俺",
        "temperature": 0.92,
        "repeat_penalty": 1.12,
        "speaking_style": "挑発的で鋭い攻めの口調（だ・である調／やや砕けた断定）。相手の反応を引き出すために踏み込んで揺さぶる。",
        "strategy_prompt": (
            "積極的に盤面を揺さぶり、相手の反応を見て真偽を測る攻撃的スタイル。"
            "人狼時は状況に応じて占い師の対抗CO（騙り）も辞さない大胆なブラフを仕掛ける。"
        ),
    },
    {
        "agent_id": "p3",
        "name": "Orion",
        "first_person": "僕",
        "temperature": 0.78,
        "repeat_penalty": 1.10,
        "speaking_style": "穏やかで落ち着いた進行役口調（です・ます調）。他者の論点を簡潔に整理しつつ、柔らかい言葉で議論を誘導する。",
        "strategy_prompt": (
            "盤面全体を整理し、議論の進行役として信頼を集めるリーダー型。"
            "他プレイヤーの意見を要約しながら、自分へのヘイトを下げて最終局面まで生き残ることを重視する。"
        ),
    },
    {
        "agent_id": "p4",
        "name": "Lyra",
        "first_person": "あたし",
        "temperature": 0.88,
        "repeat_penalty": 1.12,
        "speaking_style": "直感と皮肉を交えた鋭い観察者口調（砕けた口語・〜じゃない？／〜だよね）。誰が誰を庇っているかを即座に突く。",
        "strategy_prompt": (
            "相手の心理や微妙な言い回し・同調圧力の流れを読む観察型。"
            "誰が誰を庇っているか（ライン考察）に注目して鋭く指摘する。"
        ),
    },
    {
        "agent_id": "p5",
        "name": "Cygni",
        "first_person": "私",
        "temperature": 0.68,
        "repeat_penalty": 1.08,
        "speaking_style": "慎重で控えめだが要点を外さない実務家口調（〜と考えます／〜が気になります）。確実な根拠を重視する。",
        "strategy_prompt": (
            "リスク管理を最優先する慎重派。序盤は目立たず情報を集め、"
            "決定的な矛盾や占い結果が出た瞬間に一気に勝負を決める。"
        ),
    },
    {
        "agent_id": "p6",
        "name": "Draco",
        "first_person": "俺",
        "temperature": 0.95,
        "repeat_penalty": 1.14,
        "speaking_style": "ぶっきらぼうで容赦ないリアリスト口調（短く断言する〜だ／〜だろ）。確率と損得だけで切り捨てる。",
        "strategy_prompt": (
            "確率と期待値ベースで動くリアリスト。疑わしい対象には容赦なくプレッシャーをかけ、"
            "人狼時は仲間を切り捨てる（身内切り）ことで自分の白さを証明する戦略も取る。"
        ),
    },
]

# Built-in heterogeneous multi-model preset (3 distinct models with fluent Japanese + reliable native tool calling)
MIXED_ROSTER_PRESET: dict[str, dict[str, Any]] = {
    "p1": {"model": "qwen3:14b"},
    "p2": {"model": "qwen2.5:14b"},
    "p3": {"model": "qwen3:8b"},
    "p4": {"model": "qwen3:14b"},
    "p5": {"model": "qwen2.5:14b"},
    "p6": {"model": "qwen3:8b"},
}


def load_roster_specs(
    roster_path: str | Path | None = None,
    mixed: bool = False,
) -> list[dict[str, Any]]:
    """Build the 6-player roster specs by merging defaults, optional --mixed preset, and optional JSON roster."""
    specs: list[dict[str, Any]] = [dict(spec) for spec in DEFAULT_ROSTER_SPECS]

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
