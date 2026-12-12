"""Export VOICEVOX audio, SFX, BGM, 3D clips, and frame-accurate timeline.json for Remotion."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

from agl.broadcast.compose_official_shorts import (
    FPS,
    PORTRAIT_FILES,
    make_esports_bgm,
    make_sfx_wav,
    resolve_voicevox_speakers,
    synth_voicevox,
)


def export_bundle(storyboard_path: Path, remotion_dir: Path) -> Path:
    sb = json.loads(storyboard_path.read_text(encoding="utf-8"))
    repo_root = storyboard_path.parent.parent
    public_media = remotion_dir / "public" / "media"
    if public_media.exists():
        shutil.rmtree(public_media)
    public_media.mkdir(parents=True, exist_ok=True)

    # Copy character portraits for inline avatar pills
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
    print(f"[Remotion Bundle] VOICEVOX cast: {speakers}")

    timeline_cuts = []
    cursor_frame = 0

    for cut in sb["cuts"]:
        cid = cut["id"]
        sid = speakers[cut["speaker"]]
        voice_dst = public_media / f"{cid}_voice.wav"
        v_dur = synth_voicevox(cut["voice_text"], sid, float(cut.get("speed", 1.2)), voice_dst)

        pre_sec = float(cut.get("pre_silence", 0.0))
        pre_frames = round(pre_sec * FPS)
        dur_frames = max(18, math.ceil((pre_sec + v_dur + 0.14) * FPS))

        # Ensure 3D studio clip is guaranteed >= cut duration at CFR 30fps with dense keyframes for Remotion OffthreadVideo
        clip_src = (repo_root / cut["clip"]).resolve()
        clip_dst = public_media / f"{cid}_clip.mp4"
        target_clip_sec = (dur_frames / FPS) + 0.6
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-stream_loop", "-1", "-i", str(clip_src),
                "-t", f"{target_clip_sec:.3f}",
                "-r", str(FPS), "-g", "15",
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-an",
                str(clip_dst),
            ],
            check=True,
        )

        # Generate SFX if specified
        sfx_kind = cut.get("sfx", "none")
        sfx_rel = None
        if sfx_kind != "none":
            sfx_dst = public_media / f"{cid}_sfx.wav"
            make_sfx_wav(sfx_kind, sfx_dst)
            sfx_rel = f"media/{cid}_sfx.wav"

        timeline_cuts.append({
            "id": cid,
            "startFrame": cursor_frame,
            "durationInFrames": dur_frames,
            "preFrames": pre_frames,
            "speaker": cut["speaker"],
            "roleBadge": cut.get("role_badge", ""),
            "modelTag": cut.get("model_tag", ""),
            "headline": cut.get("headline", ""),
            "subline": cut.get("subline"),
            "style": cut.get("style", "normal"),
            "thoughtReveal": cut.get("thought_reveal"),
            "thoughtSpeaker": cut.get("thought_speaker"),
            "freezeFrame": bool(cut.get("freeze_frame", False)),
            "clipSrc": f"media/{cid}_clip.mp4",
            "voiceSrc": f"media/{cid}_voice.wav",
            "sfxSrc": sfx_rel,
            "portraitSrc": portrait_rel.get(cut["speaker"]),
        })
        cursor_frame += dur_frames
        print(f"[Remotion Bundle] Prepared {cid} ({cut['speaker']}, {dur_frames}f / {dur_frames/FPS:.2f}s)")

    # Generate continuous esports BGM
    total_sec = cursor_frame / FPS
    bgm_dst = public_media / "bgm.wav"
    make_esports_bgm(total_sec, bgm_dst)

    timeline = {
        "fps": FPS,
        "width": 1080,
        "height": 1920,
        "totalFrames": cursor_frame,
        "title": sb.get("title", "AGL OFFICIAL HIGHLIGHT"),
        "bgmSrc": "media/bgm.wav",
        "cuts": timeline_cuts,
    }
    timeline_path = remotion_dir / "src" / "timeline.json"
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Remotion Bundle] Exported {timeline_path} ({cursor_frame} frames = {total_sec:.2f}s)")
    return timeline_path


if __name__ == "__main__":
    import sys

    sb = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("matches/s3030_official_highlight.json")
    rem = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("video-editor")
    export_bundle(sb, rem)
