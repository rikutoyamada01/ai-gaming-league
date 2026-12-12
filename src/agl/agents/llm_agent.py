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
【絶対厳守ルール】
1. すべての発言・本音・投票理由は自然な日本語で書くこと（英語を混ぜない）。
2. オウム返し禁止：直前や過去の他プレイヤーの発言の言い回し・語尾・文構造をコピーしてはいけない。必ず自分固有の視点・口調でオリジナルの発言を行うこと。
3. 一人称の徹底：自分の名前を三人称（「〜は」など）で呼ばず、指定された一人称を使うこと。
4. 存在しない過去の発言や占い結果を捏造してはいけない（ただし人狼が占い師を騙るブラフを除く）。
"""

THINKING_MODEL_PREFIXES = ("qwen3", "deepseek-r1", "qwq", "gpt-oss")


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
        self.provider = (profile.provider or provider).lower()
        self.timeout_sec = timeout_sec
        self.base_url = profile.base_url or base_url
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

        first_person = self.profile.first_person or "私"
        style_line = f"口調・キャラクター性: {self.profile.speaking_style}\n" if self.profile.speaking_style else ""
        system_prompt = (
            f"{SYSTEM_HEADER}\n"
            f"あなたの名前: {self.profile.name}（ID: {self.profile.agent_id}）\n"
            f"指定一人称: 「{first_person}」（絶対に「{self.profile.name}は〜」と三人称で自称しないこと）\n"
            f"{style_line}"
            f"プレイスタイル戦略: {self.profile.strategy_prompt}\n"
        )
        user_prompt = self._format_briefing(observation, first_person=first_person)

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
            f"[AGL] {self.profile.name:<8} ({self.profile.model:<16}) | {observation.get('phase'):<16} | "
            f"{tool.name:<11} | {latency_ms/1000:.1f}s"
        )
        return AgentResponse(
            tool_name=tool.name,
            action_args=args,
            thought=final_thought,
            telemetry={
                "provider": self.provider,
                "model": self.profile.model,
                "temperature": self.profile.temperature,
                "repeat_penalty": self.profile.repeat_penalty,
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
            "generationConfig": {
                "temperature": self.profile.temperature,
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

        payload: dict[str, Any] = {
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
            "temperature": self.profile.temperature,
        }
        if self.provider == "openai":
            payload["frequency_penalty"] = round(max(0.0, min(2.0, (self.profile.repeat_penalty - 1.0) * 2.0)), 2)
        else:
            payload["repetition_penalty"] = self.profile.repeat_penalty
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

    @staticmethod
    def _supports_think_param(model_name: str) -> bool:
        low = model_name.lower()
        return any(low.startswith(prefix) for prefix in THINKING_MODEL_PREFIXES)

    @staticmethod
    def _extract_json_fallback(text: str) -> dict[str, Any]:
        """Fallback parser if a model emits JSON tool call or arguments in content instead of tool_calls."""
        s = text.strip()
        if not s:
            return {}
        # Try parsing a JSON array first (e.g. mistral-nemo: [{"name": "...", "arguments": {...}}])
        arr_start = s.find("[")
        arr_end = s.rfind("]")
        if arr_start != -1 and arr_end > arr_start:
            try:
                arr = json.loads(s[arr_start : arr_end + 1])
                if isinstance(arr, list) and arr and isinstance(arr[0], dict):
                    first = arr[0]
                    if isinstance(first.get("arguments"), dict):
                        return first["arguments"]
                    if isinstance(first.get("parameters"), dict):
                        return first["parameters"]
                    return first
            except Exception:
                pass
        start = s.find("{")
        end = s.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return {}
        try:
            obj = json.loads(s[start : end + 1])
            if isinstance(obj, dict):
                if isinstance(obj.get("arguments"), dict):
                    return obj["arguments"]
                if isinstance(obj.get("parameters"), dict):
                    return obj["parameters"]
                return obj
            return {}
        except Exception:
            return {}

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
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        tools_spec = [
            {
                "type": "function",
                "function": {
                    "name": tool_name,
                    "description": tool_desc,
                    "parameters": params_schema,
                },
            }
        ]

        total_prompt = 0
        total_completion = 0
        args: dict[str, Any] = {}
        thought = ""

        for attempt in range(2):
            payload: dict[str, Any] = {
                "model": self.profile.model,
                "stream": False,
                "messages": messages,
                "tools": tools_spec,
                "options": {
                    "temperature": self.profile.temperature,
                    "repeat_penalty": self.profile.repeat_penalty,
                    "num_predict": 512,
                },
            }
            if self.enable_think or self._supports_think_param(self.profile.model):
                payload["think"] = self.enable_think

            try:
                data = self._http_post(url, payload, headers={"Content-Type": "application/json"})
            except RuntimeError as exc:
                if "think" in payload and "think" in str(exc).lower():
                    payload.pop("think", None)
                    data = self._http_post(url, payload, headers={"Content-Type": "application/json"})
                else:
                    raise

            total_prompt += data.get("prompt_eval_count", 0)
            total_completion += data.get("eval_count", 0)
            msg = data.get("message", {})
            tool_calls = msg.get("tool_calls") or []
            if tool_calls:
                raw_args = tool_calls[0].get("function", {}).get("arguments", {})
                if isinstance(raw_args, str):
                    try:
                        args = json.loads(raw_args)
                    except Exception:
                        args = {}
                else:
                    args = raw_args or {}
            thought = str(msg.get("thinking") or msg.get("content") or "").strip()

            if args:
                break

            fallback = self._extract_json_fallback(str(msg.get("content") or ""))
            if fallback:
                args = fallback
                break

            # Retry once with explicit reminder to invoke the tool
            if attempt == 0:
                messages = [
                    *messages,
                    {"role": "assistant", "content": str(msg.get("content") or "")},
                    {
                        "role": "user",
                        "content": f"ツール `{tool_name}` が呼ばれていません。必ず `{tool_name}` をツール呼び出しで1回実行してください。",
                    },
                ]

        usage = {
            "prompt_tokens": total_prompt,
            "completion_tokens": total_completion,
            "total_tokens": total_prompt + total_completion,
        }
        return args, thought, usage

    @staticmethod
    def _format_briefing(obs: dict[str, Any], first_person: str = "私") -> str:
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

        last_speeches = [h for h in hist if h.get("type") == "speech"]
        anti_parrot = ""
        if last_speeches:
            prev = last_speeches[-1]
            anti_parrot = (
                f"\n※直前の発言者（{prev['actor_name']}）と同じ言い回し・同じ主張の繰り返しは厳禁。"
                f"別の視点・別の根拠・自分固有の口調でオリジナルの発言を行うこと。"
            )
        lines.append(
            f"\n上記を踏まえ、最も勝率が高い行動をツール呼び出しで1回実行してください。"
            f"{anti_parrot}"
            f"\n※必ず一人称「{first_person}」を使い、「{me['name']}は〜」のような三人称自称は厳禁。自然な日本語のみで答えること。"
        )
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
