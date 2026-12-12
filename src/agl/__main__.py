"""CLI entrypoint for running AGL matches (local or GitHub Actions)."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from agl.agents.base import DEFAULT_ROSTER_SPECS, AgentProfile
from agl.agents.llm_agent import LLMAgent
from agl.agents.mock_agent import MockAgent
from agl.broadcast.replay_viewer import render_replay_html
from agl.engine.short_werewolf import ShortWerewolfGame


def build_agents(
    mode: str,
    provider: str,
    model: str,
    seed: int,
    base_url: str | None = None,
    enable_think: bool = False,
) -> list:
    agents = []
    for spec in DEFAULT_ROSTER_SPECS:
        profile = AgentProfile(
            agent_id=spec["agent_id"],
            name=spec["name"],
            model="mock-v1" if mode == "mock" else model,
            strategy_prompt=spec["strategy_prompt"],
        )
        if mode == "mock":
            agents.append(MockAgent(profile, seed=seed))
        else:
            agents.append(LLMAgent(profile, provider=provider, base_url=base_url, enable_think=enable_think))
    return agents


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Gaming League (AGL) Match Runner")
    parser.add_argument("--game", default="short_werewolf", choices=["short_werewolf"])
    parser.add_argument("--mode", default="mock", choices=["mock", "live"])
    parser.add_argument("--provider", default="gemini", choices=["gemini", "openai", "vllm", "openai_compat", "ollama"])
    parser.add_argument("--model", default="gemini-2.5-flash", help="LLM model name for live mode")
    parser.add_argument("--base-url", default=None, help="Optional custom endpoint URL (e.g. Ollama)")
    parser.add_argument("--think", action="store_true", help="Enable native thinking mode (e.g. Ollama qwen3 on GPU)")
    parser.add_argument("--seed", type=int, default=None, help="Deterministic match seed")
    parser.add_argument("--rounds", type=int, default=3, help="Discussion rounds per day")
    parser.add_argument("--out", default="matches", help="Output directory for match JSON and replay HTML")
    args = parser.parse_args()

    seed = args.seed if args.seed is not None else random.randint(1000, 99999)
    print(f"[AGL] Starting game={args.game} mode={args.mode} provider={args.provider} model={args.model} seed={seed} rounds={args.rounds}")

    agents = build_agents(
        args.mode, args.provider, args.model, seed, base_url=args.base_url, enable_think=args.think
    )
    game = ShortWerewolfGame(discussion_rounds=args.rounds)
    event_log = game.run(agents, seed=seed)
    match_dict = event_log.to_dict()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{event_log.match_id}.json"
    html_path = out_dir / f"{event_log.match_id}_replay.html"

    json_path.write_text(json.dumps(match_dict, ensure_ascii=False, indent=2), encoding="utf-8")
    render_replay_html(match_dict, html_path)

    print(
        f"[AGL] Finished match_id={event_log.match_id} winner={match_dict['metadata']['winner_ja']} "
        f"events={len(event_log.events)}"
    )
    print(f"[AGL] JSON log : {json_path.resolve()}")
    print(f"[AGL] Replay UI: {html_path.resolve()}")


if __name__ == "__main__":
    main()
