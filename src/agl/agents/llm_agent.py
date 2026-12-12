"""Zero-dependency LLM Agent + Proxy supporting Gemini and OpenAI Tool Calling."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

from agl.agents.base import AgentProfile, AgentResponse, BaseAgent
from agl.engine.base import ToolSpec


SYSTEM_HEADER = """あなたは AI Gaming League (AGL) に出場する自律AI選手です。
勝利を目指して本気で駆け引き・推理・ブラフを行ってください。
必ず提供されたツールを1つだけ呼び出して行動してください。
また、ツールの引数 `inner_thought` には、他のプレイヤーには絶対に見えない「あなたの本当の本音・企み（20〜50文字の鋭い日本語）」を記入してください。
"""


class LLMAgent(BaseAgent):
    """Live LLM competitor routed through a telemetry-capturing proxy."""

    def __init__(
        self,
        profile: AgentProfile,
        provider: str = "gemini",
        timeout_sec: int = 120,
        base_url: str | None = None,
        enable_think: bool = False,
    ) -> None:
        super().__init__(profile)
        self.provider = provider.lower()
        self.timeout_sec = timeout_sec
        self.base_url = base_url
        self.enable_think = enable_think

    def act(self, observation: dict[str, Any], tools: list[ToolSpec]) -> AgentResponse:
        t0 = time.perf_counter()
        tool = tools[0]

        # Inject non-public inner_thought field into tool schema for spectator layer
        enriched_params = json.loads(json.dumps(tool.parameters))
        enriched_params.setdefault("properties", {})["inner_thought"] = {
            "type": "string",
            "description": "他プレイヤーには非公開の本音・企み（20〜50文字の鋭い日本語）",
        }
        enriched_params.setdefault("required", [])
        if "inner_thought" not in enriched_params["required"]:
            enriched_params["required"].append("inner_thought")

        system_prompt = (
            f"{SYSTEM_HEADER}\n"
            f"あなたの名前: {self.profile.name}（ID: {self.profile.agent_id}）\n"
            f"自分の名前を三人称で呼ばず、必ず一人称（「私」「俺」など）で話してください。\n"
            f"存在しない過去の発言を捏造してはいけません。\n"
            f"プレイスタイル戦略: {self.profile.strategy_prompt}\n"
        )
        user_prompt = self._format_briefing(observation)

        if self.provider == "gemini":
            args, thought, usage = self._call_gemini(system_prompt, user_prompt, tool.name, tool.description, enriched_params)
        elif self.provider in ("openai", "openai_compat", "vllm"):
            args, thought, usage = self._call_openai(system_prompt, user_prompt, tool.name, tool.description, enriched_params)
        elif self.provider == "ollama":
            args, thought, usage = self._call_ollama(system_prompt, user_prompt, tool.name, tool.description, enriched_params)
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

        inner = str(args.pop("inner_thought", "")).strip()
        final_thought = inner or thought

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        print(
            f"[AGL] {self.profile.name:<8} | {observation.get('phase'):<16} | "
            f"{tool.name:<11} | {latency_ms/1000:.1f}s"
        )
        return AgentResponse(
            tool_name=tool.name,
            action_args=args,
            thought=final_thought,
            telemetry={
                "provider": self.provider,
                "model": self.profile.model,
                "latency_ms": latency_ms,
                **usage,
            },
        )

    def _call_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        tool_name: str,
        tool_desc: str,
        params_schema: dict[str, Any],
    ) -> tuple[dict[str, Any], str, dict[str, Any]]:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set.")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.profile.model}:generateContent?key={api_key}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "tools": [
                {
                    "function_declarations": [
                        {
                            "name": tool_name,
                            "description": tool_desc,
                            "parameters": params_schema,
                        }
                    ]
                }
            ],
            "tool_config": {
                "function_calling_config": {
                    "mode": "ANY",
                    "allowed_function_names": [tool_name],
                }
            },
        }
        data = self._http_post(url, payload, headers={"Content-Type": "application/json"})
        candidates = data.get("candidates", [])
        args: dict[str, Any] = {}
        thought_parts: list[str] = []
        if candidates:
            for part in candidates[0].get("content", {}).get("parts", []):
                if "functionCall" in part:
                    args = part["functionCall"].get("args", {}) or {}
                elif "text" in part:
                    thought_parts.append(part["text"])
        meta = data.get("usageMetadata", {})
        usage = {
            "prompt_tokens": meta.get("promptTokenCount", 0),
            "completion_tokens": meta.get("candidatesTokenCount", 0),
            "total_tokens": meta.get("totalTokenCount", 0),
        }
        return args, " ".join(thought_parts).strip(), usage

    def _call_openai(
        self,
        system_prompt: str,
        user_prompt: str,
        tool_name: str,
        tool_desc: str,
        params_schema: dict[str, Any],
    ) -> tuple[dict[str, Any], str, dict[str, Any]]:
        if self.provider == "openai":
            api_key = os.environ.get("OPENAI_API_KEY")
            if not api_key:
                raise RuntimeError("OPENAI_API_KEY is not set.")
            url = (self.base_url or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        else:
            # vLLM / SGLang / llama-server / Groq / OpenRouter compatible endpoint
            api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("VLLM_API_KEY") or "EMPTY"
            base = (self.base_url or os.environ.get("VLLM_BASE_URL") or "http://127.0.0.1:8000/v1").rstrip("/")
            url = f"{base}/chat/completions"

        payload = {
            "model": self.profile.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": tool_name,
                        "description": tool_desc,
                        "parameters": params_schema,
                    },
                }
            ],
            "tool_choice": {"type": "function", "function": {"name": tool_name}},
        }
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        data = self._http_post(url, payload, headers=headers)
        msg = data["choices"][0]["message"]
        tool_calls = msg.get("tool_calls", [])
        args = json.loads(tool_calls[0]["function"]["arguments"]) if tool_calls else {}
        thought = str(msg.get("content") or "").strip()
        u = data.get("usage", {})
        usage = {
            "prompt_tokens": u.get("prompt_tokens", 0),
            "completion_tokens": u.get("completion_tokens", 0),
            "total_tokens": u.get("total_tokens", 0),
        }
        return args, thought, usage

    def _call_ollama(
        self,
        system_prompt: str,
        user_prompt: str,
        tool_name: str,
        tool_desc: str,
        params_schema: dict[str, Any],
    ) -> tuple[dict[str, Any], str, dict[str, Any]]:
        base = (self.base_url or os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").rstrip("/")
        url = f"{base}/api/chat"
        payload = {
            "model": self.profile.model,
            "stream": False,
            "think": self.enable_think,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": tool_name,
                        "description": tool_desc,
                        "parameters": params_schema,
                    },
                }
            ],
            "options": {"temperature": 0.7},
        }
        data = self._http_post(url, payload, headers={"Content-Type": "application/json"})
        msg = data.get("message", {})
        tool_calls = msg.get("tool_calls") or []
        args: dict[str, Any] = {}
        if tool_calls:
            raw_args = tool_calls[0].get("function", {}).get("arguments", {})
            args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
        thought = str(msg.get("thinking") or msg.get("content") or "").strip()
        usage = {
            "prompt_tokens": data.get("prompt_eval_count", 0),
            "completion_tokens": data.get("eval_count", 0),
            "total_tokens": data.get("prompt_eval_count", 0) + data.get("eval_count", 0),
        }
        return args, thought, usage

    @staticmethod
    def _format_briefing(obs: dict[str, Any]) -> str:
        """Convert raw observation JSON into a crystal-clear Japanese briefing."""
        me = obs["you"]
        alive = [f"{p['name']}({p['agent_id']})" for p in obs["players"] if p["alive"]]
        dead = [f"{p['name']}({p['agent_id']})" for p in obs["players"] if not p["alive"]]
        lines = [
            f"【現在状況】Day {obs['day']} / フェーズ: {obs['phase']}",
            f"【このフェーズの指示】{obs.get('phase_hint', '')}",
            f"【あなた】名前: {me['name']} ({me['agent_id']}) / 役職: {me['role_ja']} ({me['role']})",
            f"【生存者】{', '.join(alive)}",
            f"【脱落者】{', '.join(dead) if dead else 'なし'}",
        ]
        priv = obs.get("private_knowledge", {})
        if me["role"] == "seer":
            lines.append("【重要・あなただけの占い結果（確定事実）】")
            for rep in priv.get("seer_reports", []):
                lines.append(f"  - Day {rep['day']}: {rep['target_name']}({rep['target_id']}) は「{rep['result_ja']}」")
            lines.append("  ※白（人間）と確定した相手を人狼扱いしてはいけません。必要に応じて占い師COして村を導いてください。")
        elif me["role"] == "werewolf":
            allies = [f"{a['name']}({a['agent_id']})" for a in priv.get("werewolf_allies", []) if a["alive"]]
            lines.append(f"【重要・人狼の仲間】{', '.join(allies) if allies else 'なし（あなた1人）'}")
            lines.append("  ※あなたは人狼です。昼は市民のふりをして、市民陣営へ疑いを向けてください。")
            if priv.get("wolf_chats"):
                lines.append("【これまでの人狼密談】")
                for wc in priv["wolf_chats"]:
                    lines.append(f"  - Day {wc['day']} {wc['actor_name']}: {wc['message']} (襲撃案: {wc['target_name']})")
        else:
            lines.append("【陣営】あなたは市民です。発言の矛盾と占い師の真偽を見抜いて人狼2人を追放してください。")

        hist = obs.get("public_history", [])
        if not hist:
            lines.append("【これまでの公開ログ】まだ誰も発言していません。あなたが最初の発言者です。")
        else:
            lines.append("【これまでの公開ログ】")
            for h in hist:
                if h.get("type") == "speech":
                    lines.append(
                        f"  - Day {h['day']}-R{h['round']} {h['actor_name']}({h['actor_id']}): "
                        f"「{h['message']}」(疑念先: {h['suspect_name']})"
                    )
                elif h.get("type") == "exile":
                    lines.append(f"  - Day {h['day']} 追放: {h['exiled_name']} (投票: {h['vote_counts']})")
                elif h.get("type") == "last_words":
                    lines.append(f"  - Day {h['day']} {h['actor_name']}の遺言: 「{h['message']}」")
                elif h.get("type") == "night_victim":
                    lines.append(f"  - Day {h['day']} 夜襲撃: {h['victim_name']} が脱落")

        lines.append("\n上記を踏まえ、最も勝率が高い行動をツール呼び出しで1回実行してください。")
        return "\n".join(lines)

    def _http_post(self, url: str, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"LLM API HTTP {e.code}: {body[:400]}") from e
