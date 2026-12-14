"""AGL Official Highlight Shorts Audio & VOICEVOX Pipeline (Studio DSP + Expressive TTS).

Zero math.sin() buzzers:
  - Loads multi-layered 48kHz stereo PCM WAV BGM & SFX from video-editor/public/audio/
    (generated via scipy/numpy DSP in audio_studio.py).
  - Queries VOICEVOX /speakers dynamically for expressive emotion styles across commentators
    (ずんだもん, 四国めたん) and all 7+ AI players (Orion, Lyra, Vega, Draco, Kestrel,
    Cygni, Sirius, Altair).
  - Extracts exact mora-level phrase timestamps from /audio_query accent_phrases for
    Remotion active-word caption highlighting.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from typing import Any

from agl.broadcast.audio_studio import DEFAULT_AUDIO_ROOT, SAMPLE_RATE, ensure_studio_audio_assets

VOICEVOX_URL = os.environ.get("AGL_TTS_URL", "http://127.0.0.1:50021")
AIVIS_SPEAKER = os.environ.get("AGL_AIVIS_SPEAKER", "Anneli")
W, H = 1080, 1920
FPS = 30

# Speaker -> emotion -> ordered list of (VOICEVOX / AivisSpeech character name, style name)
EMOTION_CAST: dict[str, dict[str, list[tuple[str, str]]]] = {
    "announcer": {
        "normal": [(AIVIS_SPEAKER, "ノーマル")],
        "tsuntsun": [(AIVIS_SPEAKER, "ハイテンション"), (AIVIS_SPEAKER, "ノーマル")],
        "excited": [(AIVIS_SPEAKER, "ハイテンション"), (AIVIS_SPEAKER, "ノーマル")],
        "shocked": [(AIVIS_SPEAKER, "驚き"), (AIVIS_SPEAKER, "ノーマル")],
        "whisper": [(AIVIS_SPEAKER, "落ち着き"), (AIVIS_SPEAKER, "ノーマル")],
        "sad": [(AIVIS_SPEAKER, "悲しみ"), (AIVIS_SPEAKER, "ノーマル")],
    },
    "zundamon": {
        "normal": [("ずんだもん", "ノーマル"), ("ずんだもん", "あまあま")],
        "tsuntsun": [("ずんだもん", "ツンツン"), ("ずんだもん", "ノーマル")],
        "excited": [("ずんだもん", "ツンツン"), ("ずんだもん", "あまあま"), ("ずんだもん", "ノーマル")],
        "shocked": [("ずんだもん", "ヘロヘロ"), ("ずんだもん", "ツンツン"), ("ずんだもん", "ノーマル")],
        "whisper": [("ずんだもん", "ささやき"), ("ずんだもん", "ヒソヒソ"), ("ずんだもん", "ノーマル")],
        "sad": [("ずんだもん", "なみだめ"), ("ずんだもん", "ノーマル")],
    },
    "metan": {
        "normal": [("四国めたん", "ノーマル"), ("四国めたん", "ツンツン")],
        "tsuntsun": [("四国めたん", "ツンツン"), ("四国めたん", "ノーマル")],
        "excited": [("四国めたん", "ツンツン"), ("四国めたん", "ノーマル")],
        "shocked": [("四国めたん", "ツンツン"), ("四国めたん", "セクシー"), ("四国めたん", "ノーマル")],
        "whisper": [("四国めたん", "ささやき"), ("四国めたん", "ヒソヒソ"), ("四国めたん", "ノーマル")],
        "sad": [("四国めたん", "セクシー"), ("四国めたん", "ノーマル")],
    },
    "Orion": {
        "normal": [("玄野武宏", "ノーマル")],
        "tsuntsun": [("玄野武宏", "ツンギレ"), ("玄野武宏", "ノーマル")],
        "excited": [("玄野武宏", "喜び"), ("玄野武宏", "ノーマル")],
        "shocked": [("玄野武宏", "ツンギレ"), ("玄野武宏", "悲しみ"), ("玄野武宏", "ノーマル")],
        "whisper": [("玄野武宏", "悲しみ"), ("玄野武宏", "ノーマル")],
        "sad": [("玄野武宏", "悲しみ"), ("玄野武宏", "ノーマル")],
    },
    "Lyra": {
        "normal": [("もち子さん", "ノーマル"), ("冥鳴ひまり", "ノーマル")],
        "tsuntsun": [("もち子さん", "怒り"), ("もち子さん", "ノーマル")],
        "excited": [("もち子さん", "喜び"), ("もち子さん", "ノーマル")],
        "shocked": [("もち子さん", "怒り"), ("もち子さん", "泣き"), ("もち子さん", "ノーマル")],
        "whisper": [("もち子さん", "のんびり"), ("もち子さん", "ノーマル")],
        "sad": [("もち子さん", "泣き"), ("もち子さん", "ノーマル")],
    },
    "Vega": {
        "normal": [("中部つるぎ", "ノーマル"), ("波音リツ", "ノーマル")],
        "tsuntsun": [("中部つるぎ", "怒り"), ("中部つるぎ", "ノーマル")],
        "excited": [("中部つるぎ", "怒り"), ("中部つるぎ", "ノーマル")],
        "shocked": [("中部つるぎ", "おどおど"), ("中部つるぎ", "怒り"), ("中部つるぎ", "ノーマル")],
        "whisper": [("中部つるぎ", "ヒソヒソ"), ("中部つるぎ", "ノーマル")],
        "sad": [("中部つるぎ", "絶望と敗北"), ("中部つるぎ", "ノーマル")],
    },
    "Draco": {
        "normal": [("青山龍星", "ノーマル")],
        "tsuntsun": [("青山龍星", "不機嫌"), ("青山龍星", "熱血"), ("青山龍星", "ノーマル")],
        "excited": [("青山龍星", "熱血"), ("青山龍星", "喜び"), ("青山龍星", "ノーマル")],
        "shocked": [("青山龍星", "不機嫌"), ("青山龍星", "かなしみ"), ("青山龍星", "ノーマル")],
        "whisper": [("青山龍星", "囁き"), ("青山龍星", "しっとり"), ("青山龍星", "ノーマル")],
        "sad": [("青山龍星", "かなしみ"), ("青山龍星", "ノーマル")],
    },
    "Kestrel": {
        "normal": [("白上虎太郎", "ふつう")],
        "tsuntsun": [("白上虎太郎", "おこ"), ("白上虎太郎", "ふつう")],
        "excited": [("白上虎太郎", "わーい"), ("白上虎太郎", "ふつう")],
        "shocked": [("白上虎太郎", "びくびく"), ("白上虎太郎", "おこ"), ("白上虎太郎", "ふつう")],
        "whisper": [("白上虎太郎", "びくびく"), ("白上虎太郎", "ふつう")],
        "sad": [("白上虎太郎", "びえーん"), ("白上虎太郎", "ふつう")],
    },
    "Cygni": {
        "normal": [("離途", "ノーマル"), ("剣崎雌雄", "ノーマル")],
        "tsuntsun": [("離途", "シリアス"), ("剣崎雌雄", "ノーマル")],
        "excited": [("離途", "シリアス"), ("離途", "ノーマル")],
        "shocked": [("離途", "シリアス"), ("離途", "ノーマル")],
        "whisper": [("離途", "シリアス"), ("離途", "ノーマル")],
        "sad": [("離途", "シリアス"), ("離途", "ノーマル")],
    },
    "Sirius": {
        "normal": [("†聖騎士 紅桜†", "ノーマル"), ("剣崎雌雄", "ノーマル")],
        "tsuntsun": [("†聖騎士 紅桜†", "ノーマル"), ("剣崎雌雄", "ノーマル")],
        "excited": [("†聖騎士 紅桜†", "ノーマル"), ("剣崎雌雄", "ノーマル")],
        "shocked": [("†聖騎士 紅桜†", "ノーマル"), ("剣崎雌雄", "ノーマル")],
        "whisper": [("†聖騎士 紅桜†", "ノーマル"), ("剣崎雌雄", "ノーマル")],
        "sad": [("†聖騎士 紅桜†", "ノーマル"), ("剣崎雌雄", "ノーマル")],
    },
    "Altair": {
        "normal": [("雀松朱司", "ノーマル"), ("麒ヶ島宗麟", "ノーマル")],
        "tsuntsun": [("雀松朱司", "ノーマル")],
        "excited": [("雀松朱司", "ノーマル")],
        "shocked": [("雀松朱司", "ノーマル")],
        "whisper": [("雀松朱司", "ノーマル")],
        "sad": [("雀松朱司", "ノーマル")],
    },
}

# Aliases for host_a / host_b
SPEAKER_ALIASES: dict[str, str] = {
    "host_a": "zundamon",
    "host_b": "metan",
}

# Emotion tuning presets: (speed_default, intonation_scale, pitch_scale, pre_phoneme, post_phoneme)
EMOTION_PROSODY: dict[str, tuple[float, float, float, float, float]] = {
    "normal": (1.18, 1.14, 0.00, 0.01, 0.02),
    "tsuntsun": (1.22, 1.26, 0.01, 0.01, 0.02),
    "excited": (1.22, 1.30, 0.02, 0.01, 0.02),
    "shocked": (1.20, 1.30, 0.02, 0.01, 0.02),
    "whisper": (1.15, 1.10, -0.01, 0.01, 0.02),
    "sad": (1.12, 1.22, -0.02, 0.02, 0.03),
    "angry": (1.21, 1.28, 0.01, 0.01, 0.02),
    "serious": (1.16, 1.18, -0.01, 0.01, 0.02),
}

PORTRAIT_FILES: dict[str, str] = {
    "Kestrel": "studio/assets/kestrel.jpg",
    "Vega": "studio/assets/vega.jpg",
    "Orion": "studio/assets/orion.jpg",
    "Lyra": "studio/assets/lyra.jpg",
    "Cygni": "studio/assets/cygni.jpg",
    "Draco": "studio/assets/draco.jpg",
    "Sirius": "studio/assets/sirius.jpg",
    "Altair": "studio/assets/altair.jpg",
}

# Map friendly/legacy SFX tags to studio-grade WAV filenames in video-editor/public/audio/sfx/
SFX_ASSET_MAP: dict[str, str] = {
    "whoosh": "whoosh.wav",
    "gavel_boom": "gavel_boom.wav",
    "impact": "gavel_boom.wav",
    "token_clack": "token_clack.wav",
    "token": "token_clack.wav",
    "shield_save": "shield_save.wav",
    "chime": "shield_save.wav",
    "twist_riser": "twist_riser.wav",
    "riser_drop": "twist_riser.wav",
    "glitch_tick": "glitch_tick.wav",
    "pop": "glitch_tick.wav",
    "victory_sting": "victory_sting.wav",
    "fanfare": "victory_sting.wav",
}


def resolve_voicevox_speakers(base_url: str = VOICEVOX_URL) -> dict[str, dict[str, int]]:
    """Query /speakers dynamically and map every speaker + emotion to VOICEVOX speaker IDs."""
    with urllib.request.urlopen(f"{base_url}/speakers", timeout=5) as resp:
        speakers = json.loads(resp.read().decode("utf-8"))

    lookup: dict[tuple[str, str], int] = {}
    first_by_name: dict[str, int] = {}
    fallback_ids: list[int] = []
    for sp in speakers:
        name = sp.get("name", "")
        for st in sp.get("styles", []):
            sid = int(st["id"])
            lookup[(name, st.get("name", ""))] = sid
            first_by_name.setdefault(name, sid)
            fallback_ids.append(sid)

    if not fallback_ids:
        raise RuntimeError("VOICEVOX /speakers returned no speaker styles.")

    resolved: dict[str, dict[str, int]] = {}
    for role_idx, (role, emotions) in enumerate(EMOTION_CAST.items()):
        role_map: dict[str, int] = {}
        default_sid = fallback_ids[0] if role == "announcer" else fallback_ids[role_idx % len(fallback_ids)]
        for emo, prefs in emotions.items():
            found = None
            for nm, style in prefs:
                if (nm, style) in lookup:
                    found = lookup[(nm, style)]
                    break
            if found is None:
                for nm, _style in prefs:
                    if nm in first_by_name:
                        found = first_by_name[nm]
                        break
            if found is None:
                found = role_map.get("normal", default_sid)
            role_map[emo] = found
        # Normalize extra aliases
        role_map.setdefault("angry", role_map.get("tsuntsun", role_map["normal"]))
        role_map.setdefault("serious", role_map.get("tsuntsun", role_map["normal"]))
        resolved[role] = role_map

    for alias, target in SPEAKER_ALIASES.items():
        if target in resolved:
            resolved[alias] = resolved[target]
    return resolved


def pick_speaker_id(
    speakers: dict[str, dict[str, int]],
    speaker: str,
    emotion: str = "normal",
) -> int:
    canonical = SPEAKER_ALIASES.get(speaker, speaker)
    if canonical in speakers:
        emo_map = speakers[canonical]
    elif canonical == "announcer":
        emo_map = next(iter(speakers.values()))
    else:
        emo_map = speakers.get("zundamon") or next(iter(speakers.values()))
    return emo_map.get(emotion, emo_map.get("normal", next(iter(emo_map.values()))))


def _extract_highlight_keywords(headline: str) -> list[str]:
    return [m.group(2) for m in re.finditer(r"\[\[(danger|gold):([^\]]+)\]\]", headline or "")]


def _extract_mora_phrase_timings(
    query: dict[str, Any],
    actual_dur: float,
    headline: str = "",
) -> list[dict[str, Any]]:
    """Parse VOICEVOX accent_phrases -> moras (consonant_length + vowel_length) into phrase timings."""
    speed = max(0.5, float(query.get("speedScale", 1.0)))
    pre = float(query.get("prePhonemeLength", 0.01))
    post = float(query.get("postPhonemeLength", 0.02))
    phrases = query.get("accent_phrases") or []
    hl_keywords = _extract_highlight_keywords(headline)

    raw_items: list[dict[str, Any]] = []
    pitches: list[float] = []
    cursor = pre
    for ap in phrases:
        moras = ap.get("moras") or []
        p_text_parts: list[str] = []
        p_start = cursor
        max_pitch = 0.0
        for m in moras:
            p_text_parts.append(str(m.get("text", "")))
            c_len = float(m.get("consonant_length") or 0.0)
            v_len = float(m.get("vowel_length") or 0.0)
            p_val = float(m.get("pitch") or 0.0)
            if p_val > max_pitch:
                max_pitch = p_val
            cursor += (c_len + v_len) / speed
        p_end = cursor
        pause = ap.get("pause_mora")
        if pause:
            cursor += float(pause.get("vowel_length") or 0.0) / speed
        phrase_text = "".join(p_text_parts).strip()
        if phrase_text:
            is_hl = any(kw and (kw in phrase_text or phrase_text in kw) for kw in hl_keywords)
            pitches.append(max_pitch)
            raw_items.append({
                "text": phrase_text,
                "startSec": p_start,
                "endSec": max(p_start + 0.04, p_end),
                "highlight": is_hl,
                "max_pitch": max_pitch,
            })

    # Also mark the highest-pitch stressed accent phrase(s) as highlight if no direct kana match
    if raw_items and not any(it["highlight"] for it in raw_items) and pitches:
        pitch_thresh = sorted(pitches)[max(0, int(len(pitches) * 0.72) - 1)]
        for it in raw_items:
            if it["max_pitch"] >= pitch_thresh and pitch_thresh > 0.0:
                it["highlight"] = True

    # AivisSpeech / zero-mora-length fallback: distribute actual_dur proportionally by character length
    if raw_items and (cursor - pre) <= 0.01:
        total_chars = max(1, sum(len(it["text"]) for it in raw_items))
        t = 0.0
        fallback_words: list[dict[str, Any]] = []
        for idx_it, item in enumerate(raw_items):
            seg = actual_dur * (len(item["text"]) / total_chars)
            end_t = actual_dur if idx_it == len(raw_items) - 1 else min(actual_dur, t + seg)
            fallback_words.append({
                "text": item["text"],
                "startSec": round(t, 4),
                "endSec": round(max(t, end_t), 4),
                "highlight": bool(item["highlight"]),
            })
            t = end_t
        return fallback_words

    est_total = max(cursor + post, 0.05)
    # Calibrate linearly to actual WAV duration so Remotion frames never drift
    scale = actual_dur / est_total if est_total > 0 else 1.0
    words: list[dict[str, Any]] = []
    for item in raw_items:
        words.append({
            "text": item["text"],
            "startSec": round(item["startSec"] * scale, 4),
            "endSec": round(min(actual_dur, item["endSec"] * scale), 4),
            "highlight": bool(item["highlight"]),
        })
    return words


def synth_voicevox_with_timings(
    text: str,
    speaker_id: int,
    out_wav: Path,
    *,
    emotion: str = "normal",
    speed: float | None = None,
    intonation_scale: float | None = None,
    pitch_scale: float | None = None,
    pre_phoneme: float | None = None,
    post_phoneme: float | None = None,
    tempo_dynamics_scale: float | None = None,
    headline: str = "",
    apply_voice_eq: bool = True,
    base_url: str = VOICEVOX_URL,
) -> tuple[float, list[dict[str, Any]]]:
    """Synthesize expressive VOICEVOX WAV and return (duration_sec, mora_word_timings)."""
    def_speed, def_into, def_pitch, def_pre, def_post = EMOTION_PROSODY.get(
        emotion, EMOTION_PROSODY["normal"]
    )
    use_speed = float(speed) if speed is not None else def_speed
    use_into = float(intonation_scale) if intonation_scale is not None else def_into
    use_pitch = float(pitch_scale) if pitch_scale is not None else def_pitch
    use_pre = float(pre_phoneme) if pre_phoneme is not None else def_pre
    use_post = float(post_phoneme) if post_phoneme is not None else def_post

    q_url = f"{base_url}/audio_query?{urllib.parse.urlencode({'text': text, 'speaker': speaker_id})}"
    req = urllib.request.Request(q_url, data=b"", method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        query = json.loads(resp.read().decode("utf-8"))

    query["speedScale"] = use_speed
    query["intonationScale"] = use_into
    query["pitchScale"] = use_pitch
    query["volumeScale"] = 1.22
    query["prePhonemeLength"] = use_pre
    query["postPhonemeLength"] = use_post
    if tempo_dynamics_scale is not None:
        query["tempoDynamicsScale"] = float(tempo_dynamics_scale)
    query["outputSamplingRate"] = SAMPLE_RATE
    query["outputStereo"] = True

    s_url = f"{base_url}/synthesis?{urllib.parse.urlencode({'speaker': speaker_id})}"
    s_req = urllib.request.Request(
        s_url,
        data=json.dumps(query).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    raw_wav = out_wav.with_suffix(".raw.wav") if apply_voice_eq else out_wav
    with urllib.request.urlopen(s_req, timeout=60) as resp:
        raw_wav.write_bytes(resp.read())

    # Broadcast vocal clarity polish: 85Hz highpass + 3.5kHz presence lift + gentle safety peak limit
    if apply_voice_eq and shutil.which("ffmpeg"):
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(raw_wav),
                "-af", "highpass=f=85,equalizer=f=3500:t=q:w=1.2:g=2.4,alimiter=limit=0.92",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )
        raw_wav.unlink(missing_ok=True)
    elif raw_wav != out_wav:
        shutil.move(str(raw_wav), str(out_wav))

    with wave.open(str(out_wav), "rb") as wf:
        actual_dur = wf.getnframes() / float(wf.getframerate())

    words = _extract_mora_phrase_timings(query, actual_dur, headline=headline)
    return actual_dur, words


def synth_voicevox(
    text: str,
    speaker_id: int,
    speed: float,
    out_wav: Path,
    base_url: str = VOICEVOX_URL,
) -> float:
    """Backwards-compatible wrapper returning duration only."""
    dur, _ = synth_voicevox_with_timings(
        text, speaker_id, out_wav, speed=speed, base_url=base_url
    )
    return dur


def resolve_sfx_asset(kind: str, audio_root: Path = DEFAULT_AUDIO_ROOT) -> Path | None:
    """Resolve a curated studio-grade SFX WAV from video-editor/public/audio/sfx/."""
    if not kind or kind == "none":
        return None
    ensure_studio_audio_assets(audio_root)
    filename = SFX_ASSET_MAP.get(kind, f"{kind}.wav")
    candidate = audio_root / "sfx" / filename
    if candidate.exists():
        return candidate
    fallback = audio_root / "sfx" / "gavel_boom.wav"
    return fallback if fallback.exists() else None


def resolve_bgm_asset(track: str = "bgm_tense", audio_root: Path = DEFAULT_AUDIO_ROOT) -> Path:
    """Resolve a curated studio-grade BGM WAV from video-editor/public/audio/bgm/."""
    ensure_studio_audio_assets(audio_root)
    name = track if track.endswith(".wav") else f"{track}.wav"
    candidate = audio_root / "bgm" / name
    if candidate.exists():
        return candidate
    return audio_root / "bgm" / "bgm_tense.wav"
