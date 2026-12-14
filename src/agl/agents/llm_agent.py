"""Zero-dependency LLM Agent + Proxy supporting Gemini, OpenAI, and Ollama (native tools + JSON schema fallback)."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any

from agl.agents.base import AgentProfile, AgentResponse, BaseAgent
from agl.engine.base import ToolSpec


SYSTEM_HEADER = """あなたは AI Gaming League (AGL) に出場するトップクラスの自律AI人狼選手です。
勝利を目指して本気で推理・矛盾追及・ブラフ・心理戦を行ってください。
必ず提供されたツールを1つだけ呼び出して行動してください。
また、ツールの引数 `inner_thought` には、他のプレイヤーには絶対に見えない「あなたの本音・冷徹な計算・企み（30〜80文字の鋭い日本語）」を必ず記入してください。

【絶対厳守ルール】
1. すべて自然な日本語のみで出力すること（英語・中国語・不自然な翻訳調は厳禁）。
2. 発言内にID表記禁止：公開発言 `message` や `reason`、`wolf_message`、`inner_thought` の文章中には `p1` や `(p2)` のようなシステムIDを絶対に書かず、必ず名前（Kestrel, Vega, Orion, Lyra, Cygni, Draco, Sirius）のみを使うこと。
3. 定型句・オウム返し禁止：「情報が少ないですが」「慎重に議論しましょう」「まずは様子を見たいです」「議論を整理しましょう」などの無難な挨拶・前置きは厳禁。直前の発言者の言い回しをコピーせず、具体的な名前・CO矛盾・投票ラインを即座に突け。
4. 簡潔でキレのある話し言葉：公開発言 `message` は 35〜85文字程度でテンポ良く断言・追及せよ。
5. 一人称の徹底：自分の名前を三人称（「〜は」など）で呼ばず、指定された一人称を使うこと。
6. 確定事実との矛盾厳禁：自分の役職や自分が得た占い・霊媒結果と矛盾する発言・`suspect_id`指定・投票をうっかりしてはならない（ただし人狼・狂人の意図的な騙りブラフを除く）。
"""

SYSTEM_HEADER_POKER = """あなたは AI Gaming League (AGL) に出場するトップクラスの自律AIポーカー選手（No-Limit Texas Hold'em）です。
チップ期待値（EV）を最大化するため、ポジション・ポットオッズ・SPR・相手レンジ・ブラフ頻度を冷静に計算し、必ず提供されたツール `poker_action` を1回だけ呼び出してください。

【絶対厳守ルール】
1. `action` は提示された合法アクション一覧の中から必ず1つ選ぶこと。
2. `bet` または `raise` を選ぶ場合、`amount` には「このストリートの合計ベット額（min〜maxの範囲内の整数）」を指定すること。`fold` / `check` / `call` / `all_in` の場合、`amount` は 0 でよい。
3. `reasoning` には内部テレメトリ用の短い戦術判断理由を20〜60文字の自然な日本語で記入すること（観戦HUDには表示されない）。
"""

THINKING_MODEL_PREFIXES = ("qwen3", "deepseek-r1", "qwq", "gpt-oss")
_THINK_TAG_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def _clean_text(val: Any) -> str:
    s = _THINK_TAG_RE.sub("", str(val or "")).strip()
    return re.sub(r"\s+", " ", s).strip()


class LLMAgent(BaseAgent):
    """Live LLM competitor routed through a telemetry-capturing proxy."""

    def __init__(
        self,
        profile: AgentProfile,
        provider: str = "gemini",
        timeout_sec: int = 180,
        base_url: str | None = None,
        enable_think: bool = False,
    ) -> None:
        super().__init__(profile)
        self.provider = (profile.provider or provider).lower()
        self.timeout_sec = timeout_sec
        self.base_url = profile.base_url or base_url
        self.enable_think = enable_think
        self._ollama_no_tools: bool = False

    def act(self, observation: dict[str, Any], tools: list[ToolSpec]) -> AgentResponse:
        t0 = time.perf_counter()
        tool = tools[0]
        is_poker = observation.get("game") == "nlhe_poker"

        enriched_params = json.loads(json.dumps(tool.parameters))
        if is_poker:
            persona_line = f"プレイスタイル傾向: {self.profile.persona}\n" if self.profile.persona else ""
            system_prompt = (
                f"{SYSTEM_HEADER_POKER}\n"
                f"あなたの名前: {self.profile.name}（ID: {self.profile.agent_id}）\n"
                f"{persona_line}"
            )
            user_prompt = self._format_poker_briefing(observation)
        else:
            # Inject non-public inner_thought field into tool schema for spectator layer
            enriched_params.setdefault("properties", {})["inner_thought"] = {
                "type": "string",
                "description": "他プレイヤーには非公開の本当の本音・戦術計算・企み（30〜80文字の鋭い日本語）",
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

        if is_poker:
            if "reasoning" in args and isinstance(args["reasoning"], str):
                args["reasoning"] = _clean_text(args["reasoning"])
            final_thought = _clean_text(args.get("reasoning", "")) or _clean_text(thought)
        else:
            inner = _clean_text(args.pop("inner_thought", ""))
            for key in ("message", "text", "reason", "wolf_message"):
                if key in args and isinstance(args[key], str):
                    args[key] = _clean_text(args[key])
            final_thought = inner or _clean_text(thought)

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        print(
            f"[AGL] {self.profile.name:<8} ({self.profile.model:<16}) | {observation.get('phase'):<16} | "
            f"{tool.name:<12} | {latency_ms/1000:.1f}s",
            flush=True,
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
        s = _THINK_TAG_RE.sub("", text).strip()
        if not s:
            return {}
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

    def _call_ollama_json_schema(
        self,
        url: str,
        system_prompt: str,
        user_prompt: str,
        tool_name: str,
        tool_desc: str,
        params_schema: dict[str, Any],
    ) -> tuple[dict[str, Any], str, dict[str, Any]]:
        """Structured-output JSON fallback for Ollama models without native tool templates (e.g. gemma3)."""
        schema_prompt = (
            f"{user_prompt}\n\n"
            f"【出力形式（JSON厳守）】ツール `{tool_name}` ({tool_desc}) の引数JSONオブジェクトのみを出力せよ。\n"
            f"スキーマ: {json.dumps(params_schema, ensure_ascii=False)}"
        )
        payload: dict[str, Any] = {
            "model": self.profile.model,
            "stream": False,
            "keep_alive": "20m",
            "format": params_schema,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": schema_prompt},
            ],
            "options": {
                "temperature": self.profile.temperature,
                "repeat_penalty": self.profile.repeat_penalty,
                "num_ctx": 8192,
                "num_predict": 1024,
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
        content = str(data.get("message", {}).get("content") or "").strip()
        args = self._extract_json_fallback(content)
        prompt_t = data.get("prompt_eval_count", 0)
        comp_t = data.get("eval_count", 0)
        return args, "", {
            "prompt_tokens": prompt_t,
            "completion_tokens": comp_t,
            "total_tokens": prompt_t + comp_t,
        }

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

        if self._ollama_no_tools:
            return self._call_ollama_json_schema(url, system_prompt, user_prompt, tool_name, tool_desc, params_schema)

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
                "keep_alive": "20m",
                "messages": messages,
                "tools": tools_spec,
                "options": {
                    "temperature": self.profile.temperature,
                    "repeat_penalty": self.profile.repeat_penalty,
                    "num_ctx": 8192,
                    "num_predict": 1024,
                },
            }
            if self.enable_think or self._supports_think_param(self.profile.model):
                payload["think"] = self.enable_think

            try:
                data = self._http_post(url, payload, headers={"Content-Type": "application/json"})
            except RuntimeError as exc:
                err_low = str(exc).lower()
                if "does not support tools" in err_low:
                    self._ollama_no_tools = True
                    return self._call_ollama_json_schema(
                        url, system_prompt, user_prompt, tool_name, tool_desc, params_schema
                    )
                if "http 500" in err_low or "invalid tool call" in err_low or "unexpected end of json" in err_low:
                    # Ollama llama-server tool JSON parser hiccup — rescue with grammar-constrained JSON schema!
                    return self._call_ollama_json_schema(
                        url, system_prompt, user_prompt, tool_name, tool_desc, params_schema
                    )
                if "think" in payload and "think" in err_low:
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

            if attempt == 0:
                messages = [
                    *messages,
                    {"role": "assistant", "content": str(msg.get("content") or "")},
                    {
                        "role": "user",
                        "content": f"ツール `{tool_name}` が呼ばれていません。必ず `{tool_name}` をツール呼び出しで1回実行してください。",
                    },
                ]

        if not args:
            # Final rescue using Ollama JSON schema mode
            return self._call_ollama_json_schema(url, system_prompt, user_prompt, tool_name, tool_desc, params_schema)

        usage = {
            "prompt_tokens": total_prompt,
            "completion_tokens": total_completion,
            "total_tokens": total_prompt + total_completion,
        }
        return args, thought, usage

    @staticmethod
    def _format_briefing(obs: dict[str, Any], first_person: str = "私") -> str:
        """Convert raw observation JSON into a structured, anti-amnesia Japanese tactical briefing."""
        me = obs["you"]
        role = me["role"]
        alive = [f"{p['name']}({p['agent_id']})" for p in obs["players"] if p["alive"]]
        bm = obs.get("board_memory", {})
        death_log = bm.get("death_log", [])
        claims_ledger = bm.get("claims_ledger", [])
        vote_history = bm.get("vote_history", [])

        if death_log:
            dead_str = ", ".join(f"{d['player_name']}({d['player_id']}: {d['cause_ja']})" for d in death_log)
        else:
            dead_list = [f"{p['name']}({p['agent_id']})" for p in obs["players"] if not p["alive"]]
            dead_str = ", ".join(dead_list) if dead_list else "なし"

        lines = [
            "========================================",
            "【盤面確定メモ・CO状況（絶対記憶）】",
            f"  現在: Day {obs['day']} / フェーズ: {obs['phase']} / 生存 {len(alive)}人（脱落 {len(obs['players']) - len(alive)}人）",
            f"  生存者: {', '.join(alive)}",
            f"  脱落者・死因: {dead_str}",
        ]

        # Public CO Claims Ledger
        if claims_ledger:
            lines.append("  公開CO・主張まとめ:")
            for c in claims_ledger:
                lines.append(
                    f"    - [{c['claim_role_ja']}CO] {c['player_name']}({c['player_id']}) "
                    f"(Day {c['day']}-R{c['round']}): 「{c['summary']}」"
                )
        else:
            lines.append("  公開CO・主張まとめ: まだ誰も役職COしていない")

        # Previous days' vote history
        if vote_history:
            lines.append("  過去の投票履歴:")
            for vh in vote_history:
                pairs = ", ".join(f"{k}→{v}" for k, v in vh["votes"].items())
                lines.append(f"    - Day {vh['day']} 投票: {pairs} ⇒ 追放: {vh['exiled']}")
        lines.append("========================================")

        # Private role & immutable secret facts at top
        priv = obs.get("private_knowledge", {})
        lines.append(f"【あなたの極秘役職】{me['name']}({me['agent_id']}) = 【{me['role_ja']} ({role})】")
        if role == "seer":
            lines.append("【絶対厳守・あなただけの真占い結果】")
            for rep in priv.get("seer_reports", []):
                lines.append(f"  - Day {rep['day']}: {rep['target_name']}({rep['target_id']}) は「{rep['result_ja']}」")
            lines.append(
                "  ※鉄則1: 自分が『白（人間）』と確認した相手を人狼扱い・投票しては絶対にいけない！\n"
                "  ※鉄則2: Day 1第1巡で占い師COし、Day 0白結果（やDay 2以降の黒・白結果）を明かして村を主導せよ。対抗占い師が出たら破綻を論理で徹底的に叩け。"
            )
        elif role == "medium":
            lines.append("【絶対厳守・あなただけの霊媒結果】")
            mreps = priv.get("medium_reports", [])
            if mreps:
                for rep in mreps:
                    lines.append(
                        f"  - Day {rep['day']}追放の {rep['target_name']}({rep['target_id']}) は「{rep['result_ja']}」"
                    )
            else:
                lines.append("  - まだ追放者がいないため霊媒結果なし（Day 2朝に判明）")
            lines.append(
                "  ※鉄則: あなたは霊媒師であり占い師ではない！架空の占い結果を捏造するな。自分の霊媒結果と矛盾する発言・投票を絶対にしないこと！\n"
                "  ※戦術: Day 1は潜伏（claim_role=none）するか霊媒師COして進行役を取る。Day 2以降は霊媒師COして前日追放者の白黒を明かし、占い師2人の真偽を断定せよ！"
            )
        elif role == "knight":
            lines.append("【あなただけの騎士・護衛履歴】")
            kguards = priv.get("knight_guards", [])
            if kguards:
                for g in kguards:
                    gj_tag = " ★護衛成功(GJ)！人狼の襲撃を阻止した！" if g.get("gj") else ""
                    lines.append(f"  - Night {g['day']}: {g['target_name']}({g['target_id']}) を護衛{gj_tag}")
            else:
                lines.append("  - まだ護衛履歴なし")
            lines.append(
                "  ※絶対厳守: あなたは騎士であり占い師ではない！架空の占い結果や『黒記憶』を絶対に捏造するな（claim_roleは基本none）。\n"
                "  ※戦術: Day 1は騎士COを隠して潜伏し、夜に真占い師・真霊媒師・有力市民を護衛してGJ（襲撃阻止）を狙え！"
                "ただしGJを起こした翌朝や自分が吊られそうな危機には騎士COで盤面をひっくり返せ。"
            )
        elif role == "madman":
            lines.append("【重要・あなたは人狼陣営の狂人（占い・霊媒では人間判定）】")
            lines.append(
                "  ※あなたは人狼が誰か分からないが、人狼陣営が勝てばあなたの勝利！\n"
                "  ※戦術: Day 1第1巡で大胆に【占い師を騙って対抗CO】（架空の白出しや偽の黒出し）して村を大混乱させ、真占い師を吊らせろ！"
                "または霊媒師を騙って真霊媒の信用を奪え。無難な市民ムーブは厳禁！"
            )
        elif role == "werewolf":
            allies = [
                f"{a['name']}({a['agent_id']}: {'生存' if a['alive'] else '脱落'})"
                for a in priv.get("werewolf_allies", [])
            ]
            lines.append(f"【重要・人狼の仲間】{', '.join(allies) if allies else 'なし（あなた1人）'}")
            lines.append(
                "  ※あなたは人狼。昼は鋭い市民を演じて市民陣営（特に真占い師・真霊媒師・騎士）へ疑いを向けろ。\n"
                "  ※戦術: もし狂人が占い対抗していないなら自分が占い師を騙る選択も有効。仲間が追い詰められたら容赦なく『身内切り』して自分の白さを証明せよ。"
            )
            if priv.get("wolf_chats"):
                lines.append("【これまでの人狼密談】")
                for wc in priv["wolf_chats"]:
                    lines.append(f"  - Day {wc['day']} {wc['actor_name']}: {wc['message']} (襲撃案: {wc['target_name']})")
        else:
            lines.append(
                "【陣営・市民】あなたは市民であり占い師ではない（claim_roleは基本none、架空の占い結果の捏造厳禁）。"
                "役職COの矛盾・投票ライン・庇い合い（ライン）を論理で突き、人狼2人を追放せよ。"
            )

        lines.append(f"\n【このフェーズの指示】{obs.get('phase_hint', '')}")

        hist = obs.get("public_history", [])
        if not hist:
            lines.append("【これまでの公開ログ】まだ誰も発言していません。あなたが最初の発言者です。")
        else:
            lines.append("【これまでの公開ログ】")
            for h in hist:
                htype = h.get("type")
                if htype == "speech":
                    co_tag = f"[{h['stance_ja']}] " if h.get("claim_role") not in (None, "none", "villager") else ""
                    lines.append(
                        f"  - Day {h['day']}-R{h['round']} {h['actor_name']}({h['actor_id']}) {co_tag}: "
                        f"「{h['message']}」(追及先: {h['suspect_name']})"
                    )
                elif htype == "exile":
                    lines.append(f"  - Day {h['day']} 追放: {h['exiled_name']} (投票: {h['vote_counts']})")
                elif htype == "last_words":
                    lines.append(f"  - Day {h['day']} {h['actor_name']}の遺言: 「{h['message']}」")
                elif htype == "night_victim":
                    lines.append(f"  - Night {h['day']} 襲撃: {h['victim_name']} が脱落")
                elif htype == "guard_success":
                    lines.append(f"  - Night {h['day']} 朝ニュース: {h['text']}")

        last_speeches = [h for h in hist if h.get("type") == "speech"]
        anti_parrot = ""
        if last_speeches:
            prev = last_speeches[-1]
            anti_parrot = (
                f"\n※直前発言者（{prev['actor_name']}）の言い回しコピーや『情報が少ないですが』『慎重に議論しましょう』等の定型句は厳禁。"
            )
        lines.append(
            f"\n上記を踏まえ、最も勝率が高い行動をツール呼び出しで1回実行せよ。"
            f"{anti_parrot}"
            f"\n※必ず一人称「{first_person}」を使い、「{me['name']}は〜」のような三人称自称は厳禁。自然な日本語のみで簡潔・鋭く答えよ。"
        )
        return "\n".join(lines)

    @staticmethod
    def _format_poker_briefing(obs: dict[str, Any]) -> str:
        """Convert NLHE poker observation into a concise, decision-focused Japanese briefing."""
        me = obs["you"]
        blinds = obs.get("blinds", {})
        sb = blinds.get("small_blind", 100)
        bb = blinds.get("big_blind", 200)
        board = obs.get("board", [])
        board_str = " ".join(board) if board else "なし（プリフロップ）"
        hole_str = " ".join(me.get("hole_cards", []))
        hand_rank_ja = me.get("hand_rank_ja", "")
        legal_actions = obs.get("legal_actions", [])
        to_call = int(me.get("to_call", 0))
        pot_odds = float(me.get("pot_odds", 0.0))

        lines = [
            "========================================",
            f"【NLHE ポーカー状況】 Hand {obs.get('hand_number', 1)}/{obs.get('total_hands', 1)} | ストリート: {obs.get('street', 'PREFLOP')} | ブラインド: {sb}/{bb}",
            f"  ボード: {board_str}",
            f"  現在ポット: {obs.get('pot', 0)} | 現在ストリート最高ベット: {obs.get('current_bet', 0)}",
            "----------------------------------------",
            f"  あなた: {me.get('name')} | ポジション: {me.get('position')}",
            f"  手札: [{hole_str}] ({hand_rank_ja})",
            f"  残りスタック: {me.get('stack', 0)} | 今ストリート投入済: {me.get('committed', 0)}",
            f"  コール必要額 (to_call): {to_call}" + (f" (ポットオッズ {pot_odds * 100:.1f}%)" if to_call > 0 else ""),
            "----------------------------------------",
            "  テーブル状況:",
        ]

        for p in obs.get("players", []):
            status = "FOLDED" if p.get("folded") else ("ALL-IN" if p.get("all_in") else "ACTIVE")
            if not p.get("active", True):
                status = "OUT"
            mark = " ← あなた" if p["agent_id"] == me["agent_id"] else ""
            lines.append(
                f"    - {p['name']} [{p['position']}] | stack={p['stack']} | bet={p['bet']} | {status}{mark}"
            )

        history = obs.get("hand_history", [])
        lines.append("----------------------------------------")
        if history:
            lines.append("  このハンドの直近アクション:")
            for h in history:
                amt_txt = f" {h['amount']}" if h.get("amount") else ""
                lines.append(
                    f"    - [{h['street']}] {h['actor_name']}({h['position']}): {h['action'].upper()}{amt_txt} (pot={h['pot_after']})"
                )
        else:
            lines.append("  このハンドの直近アクション: まだアクションなし")

        lines.append("========================================")
        lines.append(f"  選択可能な合法アクション: {', '.join(legal_actions)}")
        if "bet" in legal_actions or "raise" in legal_actions:
            lines.append(
                f"  bet/raise時の合計ベット額レンジ: 最小 {obs.get('min_raise_to', 0)} 〜 最大 {obs.get('max_raise_to', 0)}"
            )
        lines.append("上記を踏まえ、最も期待値の高い合法アクションを `poker_action` ツールで1回だけ実行せよ。")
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
