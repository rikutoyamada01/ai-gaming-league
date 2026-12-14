"""Export expressive VOICEVOX / AivisSpeech audio, mora timestamps, studio WAV BGM/SFX,
3D clips, and frame-accurate timeline.json for Remotion 4 (AGLShorts).

Supports both:
  - Explicit storyboard JSON files (`{"cuts": [...]}`)
  - Raw `nlhe_poker` match logs (`{"game": "nlhe_poker", "events": [...]}`),
    automatically distilled into a 4-7 cut 9:16 Poker Shorts storyboard.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from agl.broadcast.compose_official_shorts import (
    FPS,
    PORTRAIT_FILES,
    pick_speaker_id,
    resolve_bgm_asset,
    resolve_sfx_asset,
    resolve_voicevox_speakers,
    synth_voicevox_with_timings,
)

_ACTION_LABELS: dict[str, str] = {
    "all_in": "ALL-IN",
    "raise": "RAISE",
    "bet": "BET",
    "call": "CALL",
    "check": "CHECK",
    "fold": "FOLD",
}

_STREET_BADGE_JA: dict[str, str] = {
    "HAND_START": "プリフロップ",
    "PREFLOP": "プリフロップ",
    "FLOP": "フロップ",
    "TURN": "ターン",
    "RIVER": "リバー",
    "SHOWDOWN": "ショーダウン",
    "HAND_RESULT": "決着",
}


def _estimate_word_timings(
    text: str,
    headline: str = "",
    chars_per_sec: float = 7.5,
) -> tuple[float, list[dict[str, Any]]]:
    """Estimate speech duration and character-ratio word timings for --no-tts dry runs."""
    clean = text.strip()
    if not clean:
        return 0.0, []
    dur = max(1.8, round(len(clean) / max(1.0, chars_per_sec), 3))
    hl_keywords = [m.group(2) for m in re.finditer(r"\[\[(danger|gold):([^\]]+)\]\]", headline or "")]

    raw_chunks = [c.strip() for c in re.split(r"[、。！？!\?\s]+", clean) if c.strip()]
    if not raw_chunks:
        raw_chunks = [clean]

    total_chars = max(1, sum(len(c) for c in raw_chunks))
    t = 0.0
    words: list[dict[str, Any]] = []
    for idx, chunk in enumerate(raw_chunks):
        seg = dur * (len(chunk) / total_chars)
        end_t = dur if idx == len(raw_chunks) - 1 else min(dur, t + seg)
        is_hl = any(kw and (kw in chunk or chunk in kw) for kw in hl_keywords)
        words.append({
            "text": chunk,
            "startSec": round(t, 4),
            "endSec": round(max(t, end_t), 4),
            "highlight": is_hl,
        })
        t = end_t
    return dur, words


def _extract_highlight_hand_events(
    match_data: dict[str, Any],
) -> tuple[int, list[dict[str, Any]]]:
    """Return (hand_number, events_in_highlight_hand)."""
    meta = match_data.get("metadata") or {}
    hi_idx = int(meta.get("highlight_hand_index", 0))
    target_hand_num = hi_idx + 1
    events = match_data.get("events") or []

    hand_events = [
        ev for ev in events
        if (ev.get("public_payload") or {}).get("hand_number") == target_hand_num
    ]
    if not hand_events:
        hand_events = [ev for ev in events if ev.get("day") == target_hand_num]
    if not hand_events and events:
        first_num = (events[0].get("public_payload") or {}).get("hand_number") or events[0].get("day") or 1
        target_hand_num = int(first_num)
        hand_events = [
            ev for ev in events
            if ((ev.get("public_payload") or {}).get("hand_number") or ev.get("day")) == target_hand_num
        ]
    return target_hand_num, hand_events


def _pick_duelists(
    match_data: dict[str, Any],
    hand_events: list[dict[str, Any]],
) -> tuple[list[str], dict[str, str], dict[str, str]]:
    """Select the 2 primary duelists in the highlight hand and build id->name / id->model maps."""
    meta = match_data.get("metadata") or {}
    raw_players = match_data.get("players") or meta.get("players") or []
    name_map: dict[str, str] = {}
    model_map: dict[str, str] = {}
    ordered_ids: list[str] = []

    for p in raw_players:
        if isinstance(p, dict):
            pid = str(p.get("agent_id") or p.get("id") or p.get("name") or "")
            if pid:
                ordered_ids.append(pid)
                name_map[pid] = str(p.get("name") or pid)
                model_map[pid] = str(p.get("model") or "")
        elif isinstance(p, str):
            ordered_ids.append(p)
            name_map[p] = p
            model_map[p] = ""

    # Prefer showdown / non-folded players or biggest total_bets contributors
    candidates: list[str] = []
    for ev in reversed(hand_events):
        pub = ev.get("public_payload") or {}
        if ev.get("event_type") == "showdown":
            revealed = pub.get("revealed_hands") or {}
            candidates = list(revealed.keys())
            if len(candidates) >= 2:
                break
        if ev.get("event_type") == "hand_result":
            total_bets = pub.get("total_bets") or {}
            winners = list(pub.get("winners") or [])
            ranked = sorted(total_bets.keys(), key=lambda k: int(total_bets.get(k, 0)), reverse=True)
            for w in winners:
                if w not in candidates:
                    candidates.append(w)
            for pid in ranked:
                if pid not in candidates:
                    candidates.append(pid)
            if len(candidates) >= 2:
                break

    duelists = [pid for pid in candidates if pid][:2]
    for pid in ordered_ids:
        if len(duelists) >= 2:
            break
        if pid not in duelists:
            duelists.append(pid)

    for pid in duelists:
        name_map.setdefault(pid, pid)
        model_map.setdefault(pid, "")
    return duelists, name_map, model_map


def _build_poker_hud(
    pub: dict[str, Any],
    hole_cards: dict[str, list[str]],
    duelist_ids: list[str],
    name_map: dict[str, str],
    action_labels: dict[str, str],
    pot_override: int | None = None,
) -> dict[str, Any]:
    """Build structured poker_hud payload for a single Remotion cut."""
    street = str(pub.get("street") or "PREFLOP")
    pot = int(pot_override if pot_override is not None else (pub.get("pot") or pub.get("pot_awarded") or 0))
    board = list(pub.get("board") or [])
    equities = pub.get("equities") or {}
    ranks_ja = pub.get("hand_ranks_ja") or {}
    stacks = pub.get("stacks") or {}
    bets = pub.get("bets") or {}
    all_in_map = pub.get("all_in") or {}

    duelists: list[dict[str, Any]] = []
    for pid in duelist_ids[:2]:
        is_all_in = bool(all_in_map.get(pid, False))
        act_lbl = action_labels.get(pid, "")
        if is_all_in and not act_lbl:
            act_lbl = "ALL-IN"
        duelists.append({
            "name": name_map.get(pid, pid),
            "holeCards": list(hole_cards.get(pid) or []),
            "equityPct": round(float(equities.get(pid, 50.0)), 1),
            "handRankJa": str(ranks_ja.get(pid) or ""),
            "stack": int(stacks.get(pid, 0)),
            "bet": int(bets.get(pid, 0)),
            "actionLabel": act_lbl,
            "isAllIn": is_all_in,
        })

    return {
        "street": street,
        "pot": pot,
        "board": board,
        "duelists": duelists,
    }


def build_poker_storyboard(
    match_data: dict[str, Any],
    *,
    speaker: str = "metan",
    default_clip: str = "",
) -> dict[str, Any]:
    """Distill an `nlhe_poker` match JSON into a 4-7 cut 9:16 Shorts storyboard (22-32s target)."""
    hand_number, hand_events = _extract_highlight_hand_events(match_data)
    duelist_ids, name_map, _model_map = _pick_duelists(match_data, hand_events)
    p1 = duelist_ids[0] if len(duelist_ids) > 0 else "p1"
    p2 = duelist_ids[1] if len(duelist_ids) > 1 else "p2"
    p1_name = name_map.get(p1, p1)
    p2_name = name_map.get(p2, p2)

    # Collect hole cards & track street-level latest actions
    hole_cards: dict[str, list[str]] = {}
    events_by_street: dict[str, list[dict[str, Any]]] = {}
    action_snapshots: dict[int, dict[str, str]] = {}
    cur_street = ""
    cur_actions: dict[str, str] = {}
    showdown_ev: dict[str, Any] | None = None
    result_ev: dict[str, Any] | None = None

    for idx, ev in enumerate(hand_events):
        pub = ev.get("public_payload") or {}
        prv = ev.get("private_payload") or {}
        if isinstance(prv.get("hole_cards"), dict):
            for k, v in prv["hole_cards"].items():
                if isinstance(v, list) and v:
                    hole_cards[str(k)] = [str(c) for c in v]
        if isinstance(pub.get("revealed_hands"), dict):
            for k, v in pub["revealed_hands"].items():
                if isinstance(v, list) and v:
                    hole_cards[str(k)] = [str(c) for c in v]

        street = str(pub.get("street") or ev.get("phase") or "")
        if street != cur_street:
            cur_street = street
            cur_actions = {}
        if ev.get("event_type") == "player_action":
            actor = str(pub.get("actor_id") or ev.get("actor_id") or "")
            raw_act = str(pub.get("action") or "").lower()
            is_ai = bool((pub.get("all_in") or {}).get(actor, False))
            if is_ai:
                cur_actions[actor] = "ALL-IN"
            elif raw_act in _ACTION_LABELS:
                bet_to = int(pub.get("bet_to") or pub.get("amount") or 0)
                lbl = _ACTION_LABELS[raw_act]
                cur_actions[actor] = f"{lbl} {bet_to:,}" if raw_act in ("bet", "raise") and bet_to > 0 else lbl
        action_snapshots[idx] = dict(cur_actions)
        events_by_street.setdefault(street, []).append({"idx": idx, "ev": ev})
        if ev.get("event_type") == "showdown":
            showdown_ev = {"idx": idx, "ev": ev}
        elif ev.get("event_type") == "hand_result":
            result_ev = {"idx": idx, "ev": ev}

    def _pick_street_key_event(street: str) -> dict[str, Any] | None:
        items = events_by_street.get(street) or []
        if not items:
            return None
        # Prefer all-in > raise/bet > last player_action > deal_community > last event
        all_ins = [
            it for it in items
            if it["ev"].get("event_type") == "player_action"
            and any(bool(v) for v in ((it["ev"].get("public_payload") or {}).get("all_in") or {}).values())
        ]
        if all_ins:
            return all_ins[-1]
        agg = [
            it for it in items
            if it["ev"].get("event_type") == "player_action"
            and str((it["ev"].get("public_payload") or {}).get("action") or "").lower() in ("raise", "bet", "all_in")
        ]
        if agg:
            return agg[-1]
        acts = [it for it in items if it["ev"].get("event_type") == "player_action"]
        if acts:
            return acts[-1]
        deals = [it for it in items if it["ev"].get("event_type") in ("deal_community", "deal_hole_cards")]
        if deals:
            return deals[-1]
        return items[-1]

    def _leader_info(pub: dict[str, Any]) -> tuple[str, float]:
        eqs = pub.get("equities") or {}
        e1 = float(eqs.get(p1, 50.0))
        e2 = float(eqs.get(p2, 50.0))
        return (p1_name, e1) if e1 >= e2 else (p2_name, e2)

    cuts: list[dict[str, Any]] = []
    top_title = f"AIポーカー決戦 {p1_name} vs {p2_name}"
    top_sub = f"HAND #{hand_number} ハイライト"
    status_strip = "AI NLHE POKER"

    # 1. Preflop Hook
    pre_item = _pick_street_key_event("PREFLOP")
    if pre_item:
        pub = pre_item["ev"].get("public_payload") or {}
        pot = int(pub.get("pot") or 0)
        hud = _build_poker_hud(pub, hole_cards, duelist_ids, name_map, action_snapshots.get(pre_item["idx"], {}))
        cuts.append({
            "id": "poker_01_preflop",
            "speaker": speaker,
            "emotion": "excited",
            "layout_mode": "closeup_9_16",
            "transition": "zoom",
            "phase_badge": f"HAND {hand_number} プリフロップ",
            "top_context_title": top_title,
            "top_context_sub": top_sub,
            "status_strip": status_strip,
            "headline": f"[[danger:AIポーカー]] {p1_name}対{p2_name}、開戦！",
            "voice_text": f"AIポーカー、{p1_name}対{p2_name}。第{hand_number}ハンド開始！",
            "style": "hook",
            "sfx": "whoosh",
            "clip": default_clip,
            "min_duration": 3.6,
            "poker_hud": hud,
        })

    prev_p1_eq = float(((pre_item["ev"].get("public_payload") or {}).get("equities") or {}).get(p1, 50.0)) if pre_item else 50.0

    # 2. Flop Beat
    flop_item = _pick_street_key_event("FLOP")
    if flop_item:
        pub = flop_item["ev"].get("public_payload") or {}
        leader_name, leader_eq = _leader_info(pub)
        cur_p1_eq = float((pub.get("equities") or {}).get(p1, 50.0))
        swing = abs(cur_p1_eq - prev_p1_eq)
        prev_p1_eq = cur_p1_eq
        hud = _build_poker_hud(pub, hole_cards, duelist_ids, name_map, action_snapshots.get(flop_item["idx"], {}))
        cuts.append({
            "id": "poker_02_flop",
            "speaker": speaker,
            "emotion": "excited" if swing >= 20 else "normal",
            "layout_mode": "closeup_9_16",
            "transition": "cut",
            "phase_badge": f"HAND {hand_number} フロップ",
            "top_context_title": top_title,
            "top_context_sub": top_sub,
            "status_strip": status_strip,
            "headline": f"フロップ展開 [[gold:{leader_name} {leader_eq:.0f}%]]",
            "voice_text": f"フロップ。{leader_name}が勝率{leader_eq:.0f}%で先行！",
            "style": "normal",
            "sfx": "token_clack",
            "clip": default_clip,
            "min_duration": 3.5,
            "poker_hud": hud,
        })

    # 3. Turn Beat
    turn_item = _pick_street_key_event("TURN")
    if turn_item:
        pub = turn_item["ev"].get("public_payload") or {}
        leader_name, leader_eq = _leader_info(pub)
        cur_p1_eq = float((pub.get("equities") or {}).get(p1, 50.0))
        swing = abs(cur_p1_eq - prev_p1_eq)
        prev_p1_eq = cur_p1_eq
        pot = int(pub.get("pot") or 0)
        is_big_swing = swing >= 25.0
        hud = _build_poker_hud(pub, hole_cards, duelist_ids, name_map, action_snapshots.get(turn_item["idx"], {}))
        cuts.append({
            "id": "poker_03_turn",
            "speaker": speaker,
            "emotion": "shocked" if is_big_swing else "excited",
            "layout_mode": "closeup_9_16",
            "transition": "slide",
            "phase_badge": f"HAND {hand_number} ターン",
            "top_context_title": top_title,
            "top_context_sub": top_sub,
            "status_strip": status_strip,
            "headline": f"[[danger:勝率激変]] {leader_name}が{leader_eq:.0f}%へ！" if is_big_swing else f"ターン勝負 ポット{pot:,}",
            "voice_text": (
                f"ターンで激変！{leader_name}が勝率{leader_eq:.0f}%へ急上昇！"
                if is_big_swing
                else f"ターン、ポット{pot:,}。{leader_name}が主導権を握る！"
            ),
            "style": "twist" if is_big_swing else "normal",
            "sfx": "twist_riser" if is_big_swing else "token_clack",
            "clip": default_clip,
            "min_duration": 3.6,
            "poker_hud": hud,
        })

    # 4. River / All-In Climax (with guaranteed bgm_silence_break)
    river_items = events_by_street.get("RIVER") or []
    river_deal = next((it for it in river_items if it["ev"].get("event_type") == "deal_community"), None)
    river_key = _pick_street_key_event("RIVER")

    # Optional separate river-deal twist cut if river card itself flips equity sharply AND there is a separate river action
    if river_deal and river_key and river_deal["idx"] != river_key["idx"]:
        d_pub = river_deal["ev"].get("public_payload") or {}
        d_p1_eq = float((d_pub.get("equities") or {}).get(p1, 50.0))
        if abs(d_p1_eq - prev_p1_eq) >= 30.0:
            leader_name, leader_eq = _leader_info(d_pub)
            d_hud = _build_poker_hud(d_pub, hole_cards, duelist_ids, name_map, {})
            cuts.append({
                "id": "poker_04_river_flip",
                "speaker": speaker,
                "emotion": "shocked",
                "layout_mode": "closeup_9_16",
                "transition": "flash",
                "phase_badge": f"HAND {hand_number} リバー",
                "top_context_title": top_title,
                "top_context_sub": top_sub,
                "status_strip": status_strip,
                "headline": f"[[danger:リバー大逆転]] {leader_name}が{leader_eq:.0f}%！",
                "voice_text": f"運命のリバー！{leader_name}が一気に{leader_eq:.0f}%へ逆転！",
                "style": "twist",
                "sfx": "twist_riser",
                "clip": default_clip,
                "min_duration": 3.6,
                "poker_hud": d_hud,
            })

    climax_item = river_key or turn_item or flop_item or pre_item
    if climax_item:
        c_pub = climax_item["ev"].get("public_payload") or {}
        c_pot = int(c_pub.get("pot") or 0)
        c_all_in = any(bool(v) for v in (c_pub.get("all_in") or {}).values())
        actor = str(c_pub.get("actor_id") or climax_item["ev"].get("actor_id") or "")
        actor_name = name_map.get(actor, p1_name)
        c_street = str(c_pub.get("street") or "RIVER")
        c_hud = _build_poker_hud(c_pub, hole_cards, duelist_ids, name_map, action_snapshots.get(climax_item["idx"], {}))
        cuts.append({
            "id": f"poker_{len(cuts)+1:02d}_climax",
            "speaker": speaker,
            "emotion": "shocked",
            "layout_mode": "closeup_9_16",
            "transition": "zoom",
            "phase_badge": f"HAND {hand_number} {_STREET_BADGE_JA.get(c_street, '勝負所')}",
            "top_context_title": top_title,
            "top_context_sub": top_sub,
            "status_strip": status_strip,
            "headline": f"[[danger:ALL-IN 決断]] ポット{c_pot:,}！" if c_all_in else f"[[danger:最終勝負]] ポット{c_pot:,}！",
            "voice_text": (
                f"{actor_name}がオールイン！ポット{c_pot:,}の大勝負！"
                if c_all_in
                else f"最終局面！{actor_name}の勝負手でポット{c_pot:,}！"
            ),
            "style": "twist",
            "bgm_silence_break": True,
            "sfx": "gavel_boom" if c_all_in else "twist_riser",
            "clip": default_clip,
            "min_duration": 4.0,
            "poker_hud": c_hud,
        })

    # 5. Showdown / Result Finale
    fin_ev = result_ev or showdown_ev
    if fin_ev:
        r_pub = fin_ev["ev"].get("public_payload") or {}
        s_pub = (showdown_ev["ev"].get("public_payload") or {}) if showdown_ev else r_pub
        winners = list(r_pub.get("winners") or [])
        winner_name = name_map.get(winners[0], winners[0]) if winners else p1_name
        win_hand_ja = str(r_pub.get("winning_hand_ja") or (r_pub.get("hand_ranks_ja") or {}).get(winners[0], "") if winners else "")
        pot_awarded = int(r_pub.get("pot_awarded") or s_pub.get("pot") or r_pub.get("pot") or 0)
        win_type = str(r_pub.get("win_type") or "showdown")
        hud_source = s_pub if showdown_ev else r_pub
        fin_hud = _build_poker_hud(
            hud_source,
            hole_cards,
            duelist_ids,
            name_map,
            {w: "WIN" for w in winners},
            pot_override=pot_awarded,
        )
        fin_hud["street"] = "SHOWDOWN" if win_type == "showdown" else "HAND_RESULT"
        hand_phrase = f"{win_hand_ja}で" if win_hand_ja else ""
        cuts.append({
            "id": f"poker_{len(cuts)+1:02d}_result",
            "speaker": speaker,
            "emotion": "excited",
            "layout_mode": "closeup_9_16",
            "transition": "flash",
            "phase_badge": f"HAND {hand_number} 決着",
            "top_context_title": top_title,
            "top_context_sub": top_sub,
            "status_strip": status_strip,
            "headline": f"[[danger:{winner_name}勝利]] {win_hand_ja or 'ポット獲得'}",
            "voice_text": f"決着！{winner_name}が{hand_phrase}ポット{pot_awarded:,}を獲得！",
            "style": "finale",
            "sfx": "victory_sting",
            "clip": default_clip,
            "min_duration": 4.0,
            "poker_hud": fin_hud,
        })

    # Safety: ensure at least one cut has bgm_silence_break
    if cuts and not any(c.get("bgm_silence_break") for c in cuts):
        idx_break = max(0, len(cuts) - 2)
        cuts[idx_break]["bgm_silence_break"] = True
        cuts[idx_break]["sfx"] = "gavel_boom"

    return {
        "title": top_title,
        "subtitle": top_sub,
        "series_tag": status_strip,
        "top_context_title": top_title,
        "top_context_sub": top_sub,
        "status_strip": status_strip,
        "bgm_track": "bgm_tense",
        "bpm": 128.0,
        "cuts": cuts,
    }


def export_bundle(
    storyboard_path: Path,
    remotion_dir: Path,
    *,
    speaker: str = "metan",
    no_tts: bool = False,
) -> Path:
    raw_data = json.loads(storyboard_path.read_text(encoding="utf-8-sig"))
    if raw_data.get("game") == "nlhe_poker" and isinstance(raw_data.get("events"), list):
        sb = build_poker_storyboard(raw_data, speaker=speaker)
        print(f"[Remotion Bundle] Auto-detected nlhe_poker match -> {len(sb['cuts'])} cuts (speaker={speaker})")
    else:
        sb = raw_data

    repo_root = storyboard_path.parent.parent
    public_dir = remotion_dir / "public"
    public_media = public_dir / "media"
    if public_media.exists():
        shutil.rmtree(public_media)
    public_media.mkdir(parents=True, exist_ok=True)

    audio_root = public_dir / "audio"

    # Copy character portraits for inline speaker badges
    portraits_dir = public_media / "portraits"
    portraits_dir.mkdir(exist_ok=True)
    portrait_rel: dict[str, str] = {}
    for name, rel in PORTRAIT_FILES.items():
        src = repo_root / rel
        if src.exists():
            dst = portraits_dir / src.name
            shutil.copy2(src, dst)
            portrait_rel[name] = f"media/portraits/{src.name}"

    speakers: dict[str, dict[str, int]] = {}
    if no_tts:
        print("[Remotion Bundle] --no-tts enabled: using estimated durations and character-ratio timings")
    else:
        speakers = resolve_voicevox_speakers()
        print(f"[Remotion Bundle] TTS speakers resolved ({len(speakers)} roles)")

    default_top_title = str(sb.get("top_context_title") or sb.get("title") or "AI人狼 公式ハイライト")
    default_top_sub = str(sb.get("top_context_sub") or sb.get("subtitle") or "")
    default_status_strip = str(sb.get("status_strip") or "7体AI頭脳戦")

    timeline_cuts: list[dict[str, Any]] = []
    cursor_frame = 0

    for idx, cut in enumerate(sb["cuts"]):
        cid = cut["id"]
        cut_speaker = cut.get("speaker") or speaker
        emotion = str(cut.get("emotion", "normal"))
        sid = -1 if no_tts else pick_speaker_id(speakers, cut_speaker, emotion)

        voice_dst = public_media / f"{cid}_voice.wav"
        voice_text = str(cut.get("voice_text") or "").strip()
        words: list[dict[str, Any]] = []

        if voice_text:
            if no_tts:
                v_dur, words = _estimate_word_timings(
                    voice_text,
                    headline=str(cut.get("headline") or ""),
                )
                voice_rel: str | None = None
            else:
                v_dur, words = synth_voicevox_with_timings(
                    voice_text,
                    sid,
                    voice_dst,
                    emotion=emotion,
                    speed=cut.get("speed"),
                    intonation_scale=cut.get("intonation_scale"),
                    pitch_scale=cut.get("pitch_scale"),
                    pre_phoneme=cut.get("pre_phoneme"),
                    post_phoneme=cut.get("post_phoneme"),
                    tempo_dynamics_scale=cut.get("tempo_dynamics_scale"),
                    headline=str(cut.get("headline") or ""),
                )
                voice_rel = f"media/{cid}_voice.wav"
        else:
            v_dur = 0.0
            voice_rel = None

        # Zero hardcoded +0.14s bloat! Tight pacing by default (0.02s post breath).
        pre_sec = float(cut.get("pre_silence", 0.0))
        bgm_silence_break = bool(cut.get("bgm_silence_break", False))
        if bgm_silence_break and pre_sec < 0.14:
            pre_sec = 0.15  # Enforce crisp 0.15s total silence break before major twists

        post_sec = float(cut.get("post_silence", 0.02))
        overlap_prev_frames = int(cut.get("overlap_prev_frames", 0))
        if idx == 0:
            overlap_prev_frames = 0

        pre_frames = round(pre_sec * FPS)
        voice_frames = max(1, math.ceil(v_dur * FPS)) if (voice_rel or (no_tts and v_dur > 0)) else 0
        min_cut_sec = float(cut.get("min_duration", 1.35))
        raw_total_sec = max(min_cut_sec, pre_sec + v_dur + post_sec)

        # J-cut lead pulls the start of this cut's voice slightly earlier into previous cut's tail
        dur_frames = max(24, math.ceil(raw_total_sec * FPS) - overlap_prev_frames)
        bgm_break_frames = int(cut.get("bgm_break_frames", round(0.15 * FPS) if bgm_silence_break else 0))

        # Ensure 3D studio clip is guaranteed >= cut duration at CFR 30fps with dense keyframes
        raw_clip = str(cut.get("clip") or "").strip()
        if raw_clip:
            clip_src = (repo_root / raw_clip).resolve()
            if not clip_src.exists():
                raise FileNotFoundError(f"Missing 3D studio clip for {cid}: {clip_src}")
            clip_dst = public_media / f"{cid}_clip.mp4"
            target_clip_sec = (dur_frames / FPS) + 0.8
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-stream_loop", "-1", "-i", str(clip_src),
                    "-t", f"{target_clip_sec:.3f}",
                    "-r", str(FPS), "-g", "15",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                    "-pix_fmt", "yuv420p", "-an",
                    str(clip_dst),
                ],
                check=True,
            )
            clip_rel = f"media/{cid}_clip.mp4"
        else:
            clip_rel = ""

        # Resolve curated studio-grade SFX WAV from public/audio/sfx/
        sfx_kind = str(cut.get("sfx", "none"))
        sfx_path = resolve_sfx_asset(sfx_kind, audio_root=audio_root)
        sfx_rel = f"audio/sfx/{sfx_path.name}" if sfx_path else None

        layout_mode = str(cut.get("layout_mode", "wide_16_9"))
        if layout_mode not in ("wide_16_9", "closeup_9_16"):
            layout_mode = "wide_16_9"

        cut_entry: dict[str, Any] = {
            "id": cid,
            "startFrame": cursor_frame,
            "durationInFrames": dur_frames,
            "preFrames": pre_frames,
            "voiceLeadFrames": overlap_prev_frames,
            "voiceDurationFrames": voice_frames,
            "bgmSilenceBreak": bgm_silence_break,
            "bgmBreakFrames": bgm_break_frames,
            "layoutMode": layout_mode,
            "transition": str(cut.get("transition", "cut")),
            "phaseBadge": str(cut.get("phase_badge", "1日目 議論")),
            "topContextTitle": str(cut.get("top_context_title", default_top_title)),
            "topContextSub": str(cut.get("top_context_sub", default_top_sub)),
            "statusStrip": str(cut.get("status_strip", default_status_strip)),
            "speaker": cut_speaker,
            "roleBadge": str(cut.get("role_badge", "")),
            "modelTag": str(cut.get("model_tag", "")),
            "headline": str(cut.get("headline", "")),
            "subline": cut.get("subline") or "",
            "style": str(cut.get("style", "normal")),
            "thoughtReveal": cut.get("thought_reveal") or "",
            "thoughtSpeaker": cut.get("thought_speaker") or "",
            "freezeFrame": bool(cut.get("freeze_frame", False)),
            "clipSrc": clip_rel,
            "voiceSrc": voice_rel or "",
            "sfxSrc": sfx_rel or "",
            "sfxVolume": float(cut.get("sfx_volume", 0.78)),
            "portraitSrc": portrait_rel.get(cut_speaker, ""),
            "words": words,
        }
        if cut.get("poker_hud") is not None:
            cut_entry["pokerHud"] = cut["poker_hud"]

        timeline_cuts.append(cut_entry)
        cursor_frame += dur_frames
        print(
            f"[Remotion Bundle] {cid} | {layout_mode} | {cut_speaker}({emotion}, sid={sid}) | "
            f"{dur_frames}f ({dur_frames/FPS:.2f}s) | {len(words)} phrases | sfx={sfx_kind}"
        )

    # Resolve studio-grade BGM WAV from public/audio/bgm/
    bgm_track = str(sb.get("bgm_track", "bgm_tense"))
    bgm_path = resolve_bgm_asset(bgm_track, audio_root=audio_root)
    bgm_rel = f"audio/bgm/{bgm_path.name}"

    total_sec = cursor_frame / FPS
    timeline = {
        "fps": FPS,
        "width": 1080,
        "height": 1920,
        "bpm": float(sb.get("bpm", 128.0)),
        "totalFrames": cursor_frame,
        "title": str(sb.get("title", "AI人狼 公式ハイライト")),
        "seriesTag": str(sb.get("series_tag", "7体AI頭脳戦")),
        "bgmSrc": bgm_rel,
        "cuts": timeline_cuts,
    }
    timeline_path = remotion_dir / "src" / "timeline.json"
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Remotion Bundle] Exported {timeline_path} ({cursor_frame} frames = {total_sec:.2f}s)")
    return timeline_path


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export Remotion 4 Shorts bundle from a storyboard or nlhe_poker match JSON."
    )
    parser.add_argument(
        "storyboard_path",
        nargs="?",
        default="matches/v2_official_highlight.json",
        help="Path to storyboard JSON or nlhe_poker match JSON.",
    )
    parser.add_argument(
        "remotion_dir",
        nargs="?",
        default="video-editor",
        help="Path to Remotion project directory.",
    )
    parser.add_argument(
        "--speaker",
        default="metan",
        help='Default narrator/commentator speaker key (e.g. "metan", "announcer").',
    )
    parser.add_argument(
        "--no-tts",
        action="store_true",
        help="Generate timeline.json with estimated durations and character-ratio word timings without a live TTS server.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    export_bundle(
        Path(args.storyboard_path),
        Path(args.remotion_dir),
        speaker=args.speaker,
        no_tts=args.no_tts,
    )
