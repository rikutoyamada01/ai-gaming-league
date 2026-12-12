"""CLI entrypoint for running AGL matches (local or Colab GPU)."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from agl.agents.base import AgentProfile, load_roster_specs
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
    roster_path: str | None = None,
    mixed: bool = False,
    num_players: int = 7,
) -> list:
    specs = load_roster_specs(roster_path=roster_path, mixed=mixed, num_players=num_players)
    agents = []
    for spec in specs:
        resolved_model = "mock-v1" if mode == "mock" else str(spec.get("model") or model)
        resolved_provider = str(spec.get("provider") or provider)
        resolved_base_url = spec.get("base_url") or base_url
        profile = AgentProfile(
            agent_id=spec["agent_id"],
            name=spec["name"],
            model=resolved_model,
            strategy_prompt=spec["strategy_prompt"],
            breeder=spec.get("breeder", "AGL Official"),
            version=spec.get("version", "v2.0"),
            provider=resolved_provider,
            base_url=resolved_base_url,
            temperature=float(spec.get("temperature", 0.7)),
            repeat_penalty=float(spec.get("repeat_penalty", 1.12)),
            speaking_style=str(spec.get("speaking_style", "")),
            first_person=str(spec.get("first_person", "私")),
            avatar_color=str(spec.get("avatar_color", "#64748b")),
            persona=str(spec.get("persona", "")),
        )
        if mode == "mock":
            agents.append(MockAgent(profile, seed=seed))
        else:
            agents.append(
                LLMAgent(
                    profile,
                    provider=resolved_provider,
                    base_url=resolved_base_url,
                    enable_think=enable_think,
                )
            )
    return agents


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Gaming League (AGL) Match Runner")
    parser.add_argument("--game", default="short_werewolf", choices=["short_werewolf"])
    parser.add_argument("--mode", default="mock", choices=["mock", "live"])
    parser.add_argument("--provider", default="gemini", choices=["gemini", "openai", "vllm", "openai_compat", "ollama"])
    parser.add_argument("--model", default="gemini-2.5-flash", help="Default LLM model name for live mode")
    parser.add_argument("--players", type=int, default=7, choices=[6, 7, 8], help="Number of players (default: 7)")
    parser.add_argument("--roster", default=None, help="Optional JSON roster file for per-player model/provider/style")
    parser.add_argument("--mixed", action="store_true", help="Use built-in heterogeneous multi-model roster preset")
    parser.add_argument("--base-url", default=None, help="Optional custom endpoint URL (e.g. Ollama)")
    parser.add_argument("--think", action="store_true", help="Enable native thinking mode (e.g. Ollama qwen3 on GPU)")
    parser.add_argument("--seed", type=int, default=None, help="Deterministic match seed")
    parser.add_argument("--rounds", type=int, default=2, help="Discussion rounds per day (default: 2)")
    parser.add_argument("--match-id", default=None, help="Optional custom match_id / output filename stem")
    parser.add_argument("--no-html", action="store_true", help="Skip generating static HTML replay")
    parser.add_argument("--out", default="matches", help="Output directory for match JSON and replay HTML")
    args = parser.parse_args()

    seed = args.seed if args.seed is not None else random.randint(1000, 99999)
    print(
        f"[AGL] Starting game={args.game} players={args.players} mode={args.mode} provider={args.provider} "
        f"model={args.model} mixed={args.mixed} roster={args.roster} seed={seed} rounds={args.rounds}",
        flush=True,
    )

    agents = build_agents(
        args.mode,
        args.provider,
        args.model,
        seed,
        base_url=args.base_url,
        enable_think=args.think,
        roster_path=args.roster,
        mixed=args.mixed,
        num_players=args.players,
    )
    for ag in agents:
        p = ag.profile
        print(
            f"[AGL]   {p.agent_id} {p.name:<8} | model={p.model:<18} | provider={p.provider or args.provider:<8} | "
            f"temp={p.temperature:.2f} | rp={p.repeat_penalty:.2f} | 1p={p.first_person} | color={p.avatar_color}",
            flush=True,
        )
    game = ShortWerewolfGame(discussion_rounds=args.rounds, match_id=args.match_id)
    event_log = game.run(agents, seed=seed)
    match_dict = event_log.to_dict()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{event_log.match_id}.json"
    json_path.write_text(json.dumps(match_dict, ensure_ascii=False, indent=2), encoding="utf-8")

    html_path = out_dir / f"{event_log.match_id}_replay.html"
    if not args.no_html:
        render_replay_html(match_dict, html_path)

    print(
        f"[AGL] Finished match_id={event_log.match_id} days={match_dict['days_played']} "
        f"winner={match_dict['metadata']['winner_ja']} events={len(event_log.events)}",
        flush=True,
    )
    print(f"[AGL] JSON log : {json_path.resolve()}", flush=True)
    if not args.no_html:
        print(f"[AGL] Replay UI: {html_path.resolve()}", flush=True)


if __name__ == "__main__":
    main()
