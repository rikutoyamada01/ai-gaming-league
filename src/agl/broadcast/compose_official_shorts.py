"""AGL Official Highlight Shorts Compositor (VOICEVOX + Broadcast Motion Graphics + Sound Design).

Uses local VOICEVOX Engine API (http://127.0.0.1:50021):
  - Official commentary: ずんだもん (speaker 3) x 四国めたん (speaker 2)
  - AI Competitors: distinct VOICEVOX characters (resolved dynamically from /speakers)
Renders clean VCT/LCK-inspired official league broadcast overlays (1080x1920, 30fps).
"""

from __future__ import annotations

import json
import math
import shutil
import struct
import subprocess
import tempfile
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


VOICEVOX_URL = "http://127.0.0.1:50021"
W, H = 1080, 1920
FPS = 30
SAMPLE_RATE = 48000

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\YuGothB.ttc",
    r"C:\Windows\Fonts\meiryob.ttc",
    r"C:\Windows\Fonts\msgothic.ttc",
]

# Preferred VOICEVOX speaker names for commentary & players
PREFERRED_CAST: dict[str, list[tuple[str, str]]] = {
    "zundamon": [("ずんだもん", "ノーマル"), ("ずんだもん", "あまあま")],
    "metan": [("四国めたん", "ノーマル"), ("四国めたん", "ツンツン")],
    "Vega": [("玄野武宏", "ノーマル"), ("青山龍星", "ノーマル"), ("剣崎雌雄", "ノーマル")],
    "Cygni": [("剣崎雌雄", "ノーマル"), ("白上虎太郎", "ふつう"), ("玄野武宏", "ノーマル")],
    "Draco": [("青山龍星", "ノーマル"), ("玄野武宏", "喜び"), ("剣崎雌雄", "ノーマル")],
    "Kestrel": [("白上虎太郎", "ふつう"), ("玄野武宏", "ノーマル")],
    "Orion": [("玄野武宏", "ノーマル"), ("青山龍星", "ノーマル")],
    "Lyra": [("冥鳴ひまり", "ノーマル"), ("春日部つむぎ", "ノーマル")],
}


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def resolve_voicevox_speakers(base_url: str = VOICEVOX_URL) -> dict[str, int]:
    """Fetch /speakers from running VOICEVOX engine and map cast keys to speaker IDs."""
    with urllib.request.urlopen(f"{base_url}/speakers", timeout=5) as resp:
        speakers = json.loads(resp.read().decode("utf-8"))

    lookup: dict[tuple[str, str], int] = {}
    fallback_ids: list[int] = []
    for sp in speakers:
        name = sp.get("name", "")
        for st in sp.get("styles", []):
            sid = int(st["id"])
            lookup[(name, st.get("name", ""))] = sid
            fallback_ids.append(sid)

    resolved: dict[str, int] = {}
    for role, prefs in PREFERRED_CAST.items():
        found = None
        for nm, style in prefs:
            if (nm, style) in lookup:
                found = lookup[(nm, style)]
                break
        if found is None:
            found = fallback_ids[len(resolved) % len(fallback_ids)]
        resolved[role] = found
    return resolved


def synth_voicevox(text: str, speaker_id: int, speed: float, out_wav: Path, base_url: str = VOICEVOX_URL) -> float:
    """Synthesize speech via VOICEVOX REST API and return audio duration in seconds."""
    q_url = f"{base_url}/audio_query?{urllib.parse.urlencode({'text': text, 'speaker': speaker_id})}"
    req = urllib.request.Request(q_url, data=b"", method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        query = json.loads(resp.read().decode("utf-8"))

    query["speedScale"] = speed
    query["volumeScale"] = 1.2
    query["prePhonemeLength"] = 0.04
    query["postPhonemeLength"] = 0.08
    query["outputSamplingRate"] = SAMPLE_RATE
    query["outputStereo"] = True

    s_url = f"{base_url}/synthesis?{urllib.parse.urlencode({'speaker': speaker_id})}"
    s_req = urllib.request.Request(
        s_url,
        data=json.dumps(query).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(s_req, timeout=60) as resp:
        out_wav.write_bytes(resp.read())

    with wave.open(str(out_wav), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def _write_stereo_wav(path: Path, samples: list[float]) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            v = max(-32767, min(32767, int(s * 32767)))
            frames.extend(struct.pack("<hh", v, v))
        wf.writeframes(bytes(frames))


def make_sfx_wav(kind: str, out_wav: Path) -> None:
    """Generate crisp esports sound design SFX (sub-bass drop, riser+drop, chime, token, fanfare)."""
    dur = 0.65 if kind in ("riser_drop", "fanfare") else 0.38
    n = int(SAMPLE_RATE * dur)
    samples = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        if kind == "impact":
            freq = 135.0 * math.exp(-t * 11.0) + 36.0
            env = math.exp(-t * 9.5)
            samples[i] = 0.72 * env * math.tanh(2.4 * math.sin(2 * math.pi * freq * t))
        elif kind == "riser_drop":
            if t < 0.25:
                f = 220.0 + (t / 0.25) * 900.0
                samples[i] = 0.28 * (t / 0.25) * math.sin(2 * math.pi * f * t)
            else:
                dt = t - 0.25
                f = 130.0 * math.exp(-dt * 10.0) + 38.0
                samples[i] = 0.75 * math.exp(-dt * 8.0) * math.tanh(2.2 * math.sin(2 * math.pi * f * dt))
        elif kind == "chime":
            val = 0.0
            for idx, f in enumerate([587.33, 880.0, 1174.66]):
                dt = max(0.0, t - idx * 0.04)
                if t >= idx * 0.04:
                    val += 0.22 * math.exp(-dt * 7.0) * math.sin(2 * math.pi * f * dt)
            samples[i] = val
        elif kind == "token":
            f = 780.0 * math.exp(-t * 25.0) + 210.0
            samples[i] = 0.55 * math.exp(-t * 22.0) * math.sin(2 * math.pi * f * t)
        elif kind == "pop":
            f = 420.0 + 260.0 * math.exp(-t * 20.0)
            samples[i] = 0.42 * math.exp(-t * 18.0) * math.sin(2 * math.pi * f * t)
        elif kind == "fanfare":
            val = 0.0
            for idx, f in enumerate([523.25, 659.25, 783.99, 1046.5]):
                dt = max(0.0, t - idx * 0.07)
                if t >= idx * 0.07:
                    val += 0.18 * math.exp(-dt * 4.5) * math.sin(2 * math.pi * f * dt)
            samples[i] = val
    _write_stereo_wav(out_wav, samples)


def make_esports_bgm(duration_sec: float, out_wav: Path) -> None:
    """Generate a sleek, energetic 124 BPM esports broadcast underscore beat."""
    n = int(SAMPLE_RATE * (duration_sec + 1.0))
    bpm = 124.0
    beat_sec = 60.0 / bpm
    bass_notes = [73.42, 73.42, 87.31, 65.41]  # D2, D2, F2, C2
    samples = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        beat_idx = int(t / beat_sec)
        bt = t % beat_sec
        # Tight kick on every beat
        kick_f = 110.0 * math.exp(-bt * 24.0) + 42.0
        kick = 0.24 * math.exp(-bt * 16.0) * math.sin(2 * math.pi * kick_f * bt)
        # Subtle pulsing synth bass
        note = bass_notes[(beat_idx // 4) % len(bass_notes)]
        pulse = 0.08 * (0.4 + 0.6 * math.exp(-(bt % (beat_sec / 2)) * 10.0)) * math.sin(2 * math.pi * note * t)
        samples[i] = kick + pulse
    _write_stereo_wav(out_wav, samples)


def _draw_outlined_text(draw: ImageDraw.ImageDraw, pos: tuple[int, int], text: str, font: Any, fill: tuple, outline: tuple = (10, 14, 24, 255), stroke: int = 7) -> None:
    x, y = pos
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke, stroke_fill=outline)


def render_official_overlay(cut: dict[str, Any], out_png: Path) -> None:
    """Render sleek VCT/LCK-inspired AGL Official Broadcast overlay PNG (1080x1920 RGBA)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Darken backdrop slightly on freeze-frame subtext reveal for dramatic focus
    if cut.get("freeze_frame"):
        draw.rectangle([(0, 0), (W, H)], fill=(8, 12, 22, 115))

    f_logo = _load_font(28)
    f_meta = _load_font(22)
    f_badge = _load_font(24)
    f_head = _load_font(60)
    f_sub = _load_font(30)
    f_th_lbl = _load_font(22)
    f_th_txt = _load_font(34)

    # 1. Official Top Broadcast Header (Safe from top edge: y=110)
    draw.rounded_rectangle([(44, 110), (144, 160)], radius=6, fill=(14, 165, 233, 255))
    draw.text((64, 119), "AGL", font=f_logo, fill=(255, 255, 255, 255))
    draw.rounded_rectangle([(154, 110), (540, 160)], radius=6, fill=(15, 23, 42, 225))
    draw.text((174, 123), f"OFFICIAL // {cut.get('model_tag', 'MATCH #3030')}", font=f_meta, fill=(226, 232, 240, 255))

    # 2. Active Speaker / Player Broadcast Lower-Third Plate (Safe zone: y=1080..1460, right margin >= 150px)
    style = cut.get("style", "normal")
    accent_map = {
        "hook": (244, 63, 94, 255),
        "danger": (244, 63, 94, 255),
        "player_danger": (244, 63, 94, 255),
        "player_wolf": (225, 29, 72, 255),
        "player_seer": (14, 165, 233, 255),
        "player_hero": (245, 158, 11, 255),
        "highlight": (245, 158, 11, 255),
        "analyst": (56, 189, 248, 255),
        "finale": (245, 158, 11, 255),
    }
    accent = accent_map.get(style, (14, 165, 233, 255))

    # Role / Speaker Broadcast Tag
    speaker = cut["speaker"].upper()
    if speaker == "ZUNDAMON":
        speaker_disp = "解説 // ずんだもん"
    elif speaker == "METAN":
        speaker_disp = "公式分析 // 四国めたん"
    else:
        speaker_disp = f"PLAYER // {speaker}  [{cut.get('role_badge', '')}]"

    tag_y = 270
    draw.rectangle([(48, tag_y), (60, tag_y + 44)], fill=accent)
    draw.rectangle([(60, tag_y), (780, tag_y + 44)], fill=(15, 23, 42, 235))
    draw.text((78, tag_y + 8), speaker_disp, font=f_badge, fill=(248, 250, 252, 255))

    # Main Kinetic Headline (Bold, clean, high contrast, strictly inside safe zone)
    headline = cut.get("headline", "")
    head_fill = (254, 240, 138, 255) if style in ("hook", "player_hero", "highlight", "finale") else (255, 255, 255, 255)
    _draw_outlined_text(draw, (48, tag_y + 60), headline, f_head, fill=head_fill, stroke=8)

    if cut.get("subline"):
        _draw_outlined_text(draw, (52, tag_y + 142), cut["subline"], f_sub, fill=(203, 213, 225, 255), stroke=5)

    # 3. Time-Axis Classified Subtext Card (only on freeze-frame reveal!)
    if cut.get("thought_reveal"):
        cy0, cy1 = 1350, 1545
        draw.rounded_rectangle([(48, cy0), (920, cy1)], radius=14, fill=(38, 16, 78, 242), outline=(167, 139, 250, 255), width=4)
        draw.rounded_rectangle([(68, cy0 + 18), (470, cy0 + 54)], radius=6, fill=(124, 58, 237, 255))
        draw.text((82, cy0 + 24), f"SUBTEXT // {cut.get('thought_speaker', 'AI')}", font=f_th_lbl, fill=(255, 255, 255, 255))
        # Wrap thought text cleanly
        txt = cut["thought_reveal"]
        lines = [txt[i:i + 22] for i in range(0, len(txt), 22)][:2]
        ty = cy0 + 72
        for ln in lines:
            draw.text((70, ty), f"「{ln}」" if len(lines) == 1 else ln, font=f_th_txt, fill=(245, 243, 255, 255))
            ty += 46

    img.save(out_png)


def compose_official_highlight(storyboard_path: Path, output_mp4: Path) -> Path:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found on PATH.")

    sb = json.loads(storyboard_path.read_text(encoding="utf-8"))
    repo_root = storyboard_path.parent.parent
    speakers = resolve_voicevox_speakers()
    print(f"[AGL Official] VOICEVOX cast resolved: {speakers}")

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        seg_paths: list[Path] = []
        total_dur = 0.0

        for idx, cut in enumerate(sb["cuts"]):
            cid = cut["id"]
            sid = speakers[cut["speaker"]]
            voice_wav = tmp_dir / f"{cid}_voice.wav"
            v_dur = synth_voicevox(cut["voice_text"], sid, float(cut.get("speed", 1.2)), voice_wav)
            pre = float(cut.get("pre_silence", 0.0))
            seg_dur = round(pre + v_dur + 0.14, 3)
            total_dur += seg_dur

            # Render crisp broadcast overlay PNG
            ov_png = tmp_dir / f"{cid}_ov.png"
            render_official_overlay(cut, ov_png)

            # Prepare SFX audio track if needed
            sfx_kind = cut.get("sfx", "none")
            clip_path = (repo_root / cut["clip"]).resolve()
            seg_mp4 = tmp_dir / f"{cid}_seg.mp4"

            v_filter = (
                f"[0:v]trim=0:{seg_dur:.3f},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H}[base];"
                f"[base][1:v]overlay=0:0:shortest=1[vout]"
            )
            pre_ms = int(pre * 1000)
            if sfx_kind != "none":
                sfx_wav = tmp_dir / f"{cid}_sfx.wav"
                make_sfx_wav(sfx_kind, sfx_wav)
                a_filter = (
                    f"[2:a]adelay={pre_ms}|{pre_ms},apad=whole_dur={seg_dur:.3f}[va];"
                    f"[3:a]volume=0.75,apad=whole_dur={seg_dur:.3f}[sa];"
                    f"[va][sa]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]"
                )
                cmd = [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-stream_loop", "-1", "-i", str(clip_path),
                    "-loop", "1", "-i", str(ov_png),
                    "-i", str(voice_wav),
                    "-i", str(sfx_wav),
                    "-filter_complex", f"{v_filter};{a_filter}",
                    "-map", "[vout]", "-map", "[aout]",
                    "-t", f"{seg_dur:.3f}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
                    "-c:a", "aac", "-ar", str(SAMPLE_RATE), "-ac", "2", "-b:a", "192k",
                    str(seg_mp4),
                ]
            else:
                a_filter = f"[2:a]adelay={pre_ms}|{pre_ms},apad=whole_dur={seg_dur:.3f}[aout]"
                cmd = [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-stream_loop", "-1", "-i", str(clip_path),
                    "-loop", "1", "-i", str(ov_png),
                    "-i", str(voice_wav),
                    "-filter_complex", f"{v_filter};{a_filter}",
                    "-map", "[vout]", "-map", "[aout]",
                    "-t", f"{seg_dur:.3f}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
                    "-c:a", "aac", "-ar", str(SAMPLE_RATE), "-ac", "2", "-b:a", "192k",
                    str(seg_mp4),
                ]
            subprocess.run(cmd, check=True)
            seg_paths.append(seg_mp4)
            print(f"[AGL Official] Built {cid} ({cut['speaker']}, {seg_dur:.2f}s)")

        # Concat all cuts
        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_paths), encoding="utf-8")
        raw_mp4 = tmp_dir / "raw_concat.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(raw_mp4)],
            check=True,
        )

        # Mix sleek 124 BPM esports BGM underneath
        bgm_wav = tmp_dir / "bgm.wav"
        make_esports_bgm(total_dur, bgm_wav)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(raw_mp4),
                "-i", str(bgm_wav),
                "-filter_complex",
                "[1:a]volume=0.14[bgm];[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=1:normalize=0,alimiter=limit=0.92[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-ar", str(SAMPLE_RATE), "-b:a", "192k",
                str(output_mp4),
            ],
            check=True,
        )

    print(f"[AGL Official] Completed: {output_mp4.resolve()} (target_dur={total_dur:.2f}s)")
    return output_mp4


if __name__ == "__main__":
    import sys

    sb_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("matches/s3030_official_highlight.json")
    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("matches/agl_official_highlight_s3030.mp4")
    compose_official_highlight(sb_path, out_path)
