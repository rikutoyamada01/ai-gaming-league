"""Export expressive VOICEVOX audio, mora timestamps, studio WAV BGM/SFX, 3D clips,
and frame-accurate timeline.json for Remotion 4 (AGLShorts)."""

from __future__ import annotations

import json
import math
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


def export_bundle(storyboard_path: Path, remotion_dir: Path) -> Path:
    sb = json.loads(storyboard_path.read_text(encoding="utf-8-sig"))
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

    speakers = resolve_voicevox_speakers()
    print(f"[Remotion Bundle] VOICEVOX speakers resolved ({len(speakers)} roles)")

    default_top_title = str(sb.get("top_context_title") or sb.get("title") or "AGL // AI人狼公式ハイライト")
    default_top_sub = str(sb.get("top_context_sub") or sb.get("subtitle") or "")
    default_status_strip = str(sb.get("status_strip") or "7体AI頭脳戦")

    timeline_cuts: list[dict[str, Any]] = []
    cursor_frame = 0

    for idx, cut in enumerate(sb["cuts"]):
        cid = cut["id"]
        speaker = cut["speaker"]
        emotion = str(cut.get("emotion", "normal"))
        sid = pick_speaker_id(speakers, speaker, emotion)

        voice_dst = public_media / f"{cid}_voice.wav"
        voice_text = str(cut.get("voice_text") or "").strip()
        words: list[dict[str, Any]] = []

        if voice_text:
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
                headline=str(cut.get("headline") or ""),
            )
            voice_rel: str | None = f"media/{cid}_voice.wav"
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
        voice_frames = max(1, math.ceil(v_dur * FPS)) if voice_rel else 0
        min_cut_sec = float(cut.get("min_duration", 1.35))
        raw_total_sec = max(min_cut_sec, pre_sec + v_dur + post_sec)

        # J-cut lead pulls the start of this cut's voice slightly earlier into previous cut's tail
        dur_frames = max(24, math.ceil(raw_total_sec * FPS) - overlap_prev_frames)
        bgm_break_frames = int(cut.get("bgm_break_frames", round(0.15 * FPS) if bgm_silence_break else 0))

        # Ensure 3D studio clip is guaranteed >= cut duration at CFR 30fps with dense keyframes
        clip_src = (repo_root / cut["clip"]).resolve()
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

        # Resolve curated studio-grade SFX WAV from public/audio/sfx/
        sfx_kind = str(cut.get("sfx", "none"))
        sfx_path = resolve_sfx_asset(sfx_kind, audio_root=audio_root)
        sfx_rel = f"audio/sfx/{sfx_path.name}" if sfx_path else None

        layout_mode = str(cut.get("layout_mode", "wide_16_9"))
        if layout_mode not in ("wide_16_9", "closeup_9_16"):
            layout_mode = "wide_16_9"

        timeline_cuts.append({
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
            "phaseBadge": str(cut.get("phase_badge", "DAY 1 // 議論")),
            "topContextTitle": str(cut.get("top_context_title", default_top_title)),
            "topContextSub": str(cut.get("top_context_sub", default_top_sub)),
            "statusStrip": str(cut.get("status_strip", default_status_strip)),
            "speaker": speaker,
            "roleBadge": str(cut.get("role_badge", "")),
            "modelTag": str(cut.get("model_tag", "")),
            "headline": str(cut.get("headline", "")),
            "subline": cut.get("subline") or "",
            "style": str(cut.get("style", "normal")),
            "thoughtReveal": cut.get("thought_reveal") or "",
            "thoughtSpeaker": cut.get("thought_speaker") or "",
            "freezeFrame": bool(cut.get("freeze_frame", False)),
            "clipSrc": f"media/{cid}_clip.mp4",
            "voiceSrc": voice_rel or "",
            "sfxSrc": sfx_rel or "",
            "sfxVolume": float(cut.get("sfx_volume", 0.78)),
            "portraitSrc": portrait_rel.get(speaker, ""),
            "words": words,
        })
        cursor_frame += dur_frames
        print(
            f"[Remotion Bundle] {cid} | {layout_mode} | {speaker}({emotion}, sid={sid}) | "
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
        "title": str(sb.get("title", "AGL // AI人狼公式ハイライト")),
        "seriesTag": str(sb.get("series_tag", "7体AI頭脳戦")),
        "bgmSrc": bgm_rel,
        "cuts": timeline_cuts,
    }
    timeline_path = remotion_dir / "src" / "timeline.json"
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Remotion Bundle] Exported {timeline_path} ({cursor_frame} frames = {total_sec:.2f}s)")
    return timeline_path


if __name__ == "__main__":
    import sys

    sb = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("matches/v2_official_highlight.json")
    rem = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("video-editor")
    export_bundle(sb, rem)
