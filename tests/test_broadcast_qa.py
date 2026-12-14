"""Tests for broadcast pipeline utilities and QA audit gates."""

from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path

from agl.agents.base import AgentProfile
from agl.agents.mock_agent import MockAgent
from agl.broadcast.compose_official_shorts import _extract_mora_phrase_timings
from agl.broadcast.export_remotion_bundle import build_poker_storyboard
from agl.engine.nlhe_poker import NLHEPokerGame
from agl.engine.short_werewolf import ShortWerewolfGame

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_qa_audit():
    spec = importlib.util.spec_from_file_location("qa_audit", REPO_ROOT / "scripts" / "qa_audit.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _build_mock_poker_match() -> dict:
    profiles = [
        AgentProfile(agent_id=f"p{i}", name=f"Player{i}", model="mock", strategy_prompt="")
        for i in range(4)
    ]
    agents = [MockAgent(p, seed=100 + i) for i, p in enumerate(profiles)]
    game = NLHEPokerGame(
        hands=3,
        starting_stack=5000,
        small_blind=50,
        big_blind=100,
        equity_trials=60,
        match_id="qa_mock_poker",
    )
    return game.run(agents, seed=42).to_dict()


def _build_mock_werewolf_match() -> dict:
    profiles = [
        AgentProfile(agent_id=f"w{i}", name=f"WolfP{i}", model="mock", strategy_prompt="")
        for i in range(6)
    ]
    agents = [MockAgent(p, seed=200 + i) for i, p in enumerate(profiles)]
    game = ShortWerewolfGame(discussion_rounds=1, max_days=4, match_id="qa_mock_werewolf")
    return game.run(agents, seed=42).to_dict()


def test_extract_mora_phrase_timings_zero_mora_fallback() -> None:
    """Zero-mora-length queries (e.g. AivisSpeech) must produce monotonic spans summing to actual_dur."""
    query = {
        "speedScale": 1.0,
        "prePhonemeLength": 0.01,
        "postPhonemeLength": 0.02,
        "accent_phrases": [
            {
                "moras": [
                    {"text": "オ", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 5.2},
                    {"text": "ー", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 5.5},
                    {"text": "ル", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 5.1},
                    {"text": "イ", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 5.0},
                    {"text": "ン", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 4.9},
                ],
                "pause_mora": None,
            },
            {
                "moras": [
                    {"text": "シ", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 4.8},
                    {"text": "ョ", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 4.9},
                    {"text": "ウ", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 4.7},
                    {"text": "ダ", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 4.6},
                    {"text": "ウ", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 4.5},
                    {"text": "ン", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 4.4},
                ],
                "pause_mora": None,
            },
            {
                "moras": [
                    {"text": "決", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 5.8},
                    {"text": "着", "consonant_length": 0.0, "vowel_length": 0.0, "pitch": 5.9},
                ],
                "pause_mora": None,
            },
        ],
    }
    actual_dur = 2.6
    words = _extract_mora_phrase_timings(query, actual_dur=actual_dur, headline="オールイン決着")

    assert len(words) == 3
    assert words[0]["startSec"] == 0.0
    assert abs(words[-1]["endSec"] - actual_dur) <= 1e-3

    total_span = 0.0
    prev_end = 0.0
    for w in words:
        assert w["endSec"] > w["startSec"], f"Non-positive span: {w}"
        assert w["startSec"] >= prev_end - 1e-4, f"Non-monotonic timing: {w} after {prev_end}"
        total_span += w["endSec"] - w["startSec"]
        prev_end = w["endSec"]
    assert abs(total_span - actual_dur) <= 1e-3


def test_build_poker_storyboard_produces_hud_and_silence_break() -> None:
    """build_poker_storyboard must emit valid cuts with poker_hud and bgm_silence_break."""
    match_data = _build_mock_poker_match()
    storyboard = build_poker_storyboard(match_data)

    cuts = storyboard.get("cuts") or []
    assert len(cuts) >= 3
    assert any(isinstance(c.get("poker_hud"), dict) and c["poker_hud"] for c in cuts)
    assert any(bool(c.get("bgm_silence_break")) for c in cuts)
    for cut in cuts:
        assert cut.get("id")
        assert cut.get("voice_text")
        assert cut.get("headline")


def test_qa_audit_match_poker_and_werewolf(tmp_path: Path) -> None:
    """audit_match must pass valid poker & werewolf JSONs and fail corrupted poker logs."""
    qa_audit = _load_qa_audit()

    poker_data = _build_mock_poker_match()
    poker_path = tmp_path / "mock_poker.json"
    poker_path.write_text(json.dumps(poker_data, ensure_ascii=False), encoding="utf-8")
    assert qa_audit.audit_match(poker_path) == 0

    ww_data = _build_mock_werewolf_match()
    ww_path = tmp_path / "mock_werewolf.json"
    ww_path.write_text(json.dumps(ww_data, ensure_ascii=False), encoding="utf-8")
    assert qa_audit.audit_match(ww_path) == 0

    # Corrupt chip conservation in poker match -> must fail
    bad_poker = json.loads(json.dumps(poker_data))
    for ev in bad_poker["events"]:
        if ev["event_type"] == "player_action":
            ev["public_payload"]["pot"] += 777
            break
    bad_path = tmp_path / "bad_poker.json"
    bad_path.write_text(json.dumps(bad_poker, ensure_ascii=False), encoding="utf-8")
    assert qa_audit.audit_match(bad_path) == 1


def test_zero_utf8_bom_in_src_and_scripts() -> None:
    """No .py file under src/ or scripts/ may start with a UTF-8 BOM, and all must parse."""
    bom_files: list[str] = []
    for folder in ("src", "scripts"):
        for py_path in (REPO_ROOT / folder).rglob("*.py"):
            raw = py_path.read_bytes()
            if raw.startswith(b"\xef\xbb\xbf"):
                bom_files.append(str(py_path.relative_to(REPO_ROOT)))
            ast.parse(raw.decode("utf-8"), filename=str(py_path))
    assert bom_files == [], f"UTF-8 BOM found in: {bom_files}"
