"""AGL Official Highlight Shorts Compositor (Full-Bleed 9:16 VCT/LoL Branding + VOICEVOX).

Design rules distilled from real YouTube Shorts visual benchmark (VCT / LoL / M-League / 1M+ Werewolf):
  - Full-bleed 9:16 3D tabletop studio footage for maximum vertical punch.
  - Top 11% (y=0..215): Sleek VCT-style dark gradient brand header with ONE minimal centered
    monochrome `AGL` emblem + `MATCH #3030` (eliminates duplicate corner HUD clutter).
  - Center (y=12%..62%): 100% unobstructed 2.5D character faces & tabletop action.
  - Caption band (y=63%..74%): NO boxy rectangles — crisp centered white bold Gothic with
    speaker-colored double stroke + outer drop shadow + inline 42px portrait badge.
  - Bottom 24% (y=76%..100%): Strictly empty safe zone for YouTube Shorts UI chrome.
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

# Speaker-coded stroke colors (instant attribution without clunky boxes)
SPEAKER_COLORS: dict[str, tuple[int, int, int, int]] = {
    "zundamon": (22, 163, 74, 255),    # Zundamon vibrant green
    "metan": (219, 39, 119, 255),      # Metan crisp magenta-rose
    "Cygni": (2, 132, 199, 255),       # Seer cyan-blue
    "Vega": (225, 29, 72, 255),        # Vega crimson
    "Draco": (124, 58, 237, 255),      # Draco wolf indigo-violet
    "Kestrel": (14, 165, 233, 255),
    "Orion": (217, 119, 6, 255),
    "Lyra": (16, 185, 129, 255),
}

PORTRAIT_FILES: dict[str, str] = {
    "Kestrel": "studio/assets/kestrel.jpg",
    "Vega": "studio/assets/vega.jpg",
    "Orion": "studio/assets/orion.jpg",
    "Lyra": "studio/assets/lyra.jpg",
    "Cygni": "studio/assets/cygni.jpg",
    "Draco": "studio/assets/draco.jpg",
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
    n = int(SAMPLE_RATE * (duration_sec + 1.0))
    bpm = 124.0
    beat_sec = 60.0 / bpm
    bass_notes = [73.42, 73.42, 87.31, 65.41]
    samples = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        beat_idx = int(t / beat_sec)
        bt = t % beat_sec
        kick_f = 110.0 * math.exp(-bt * 24.0) + 42.0
        kick = 0.24 * math.exp(-bt * 16.0) * math.sin(2 * math.pi * kick_f * bt)
        note = bass_notes[(beat_idx // 4) % len(bass_notes)]
        pulse = 0.08 * (0.4 + 0.6 * math.exp(-(bt % (beat_sec / 2)) * 10.0)) * math.sin(2 * math.pi * note * t)
        samples[i] = kick + pulse
    _write_stereo_wav(out_wav, samples)


def _draw_double_stroke_centered(
    draw: ImageDraw.ImageDraw,
    center_x: int,
    y: int,
    text: str,
    font: Any,
    fill: tuple,
    inner_stroke: tuple,
    outer_shadow: tuple = (8, 12, 20, 235),
) -> int:
    """Draw 2-layer outlined Japanese caption (outer dark shadow + speaker-color border + bright fill)."""
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = center_x - tw // 2
    # Outer dark shadow halo
    draw.text((x, y + 4), text, font=font, fill=outer_shadow, stroke_width=13, stroke_fill=outer_shadow)
    # Speaker-colored stroke + crisp bright fill
    draw.text((x, y), text, font=font, fill=fill, stroke_width=7, stroke_fill=inner_stroke)
    return th


def _wrap_short_lines(text: str, max_chars: int = 12) -> list[str]:
    clean = text.replace("「", "").replace("」", "")
    if len(clean) <= max_chars:
        return [text]
    mid = len(text) // 2
    # Try splitting near punctuation if available
    for sep in ("、", "！", "？", " ", "　"):
        idx = text.find(sep)
        if 3 <= idx <= max_chars:
            return [text[: idx + 1].strip(), text[idx + 1 :].strip()]
    return [text[:mid], text[mid:]]


def render_official_overlay(cut: dict[str, Any], repo_root: Path, out_png: Path) -> None:
    """Render full-bleed 9:16 VCT/LoL-grade AGL official broadcast overlay."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Darken backdrop subtly on freeze-frame subtext reveal
    if cut.get("freeze_frame"):
        draw.rectangle([(0, 0), (W, H)], fill=(8, 11, 20, 120))

    # 1. VCT/LoL-style Top Brand Header Bar (y=0..205): covers raw studio corner HUD cleanly
    for y in range(205):
        alpha = 248 if y < 145 else int(248 * (1.0 - (y - 145) / 60.0))
        draw.line([(0, y), (W, y)], fill=(10, 14, 24, max(0, alpha)))

    # Single minimalist centered monochrome brand emblem + match tag (zero corner bloat!)
    f_emblem = _load_font(28)
    f_submeta = _load_font(20)
    brand_text = "AGL"
    bb = draw.textbbox((0, 0), brand_text, font=f_emblem)
    bw = bb[2] - bb[0]
    # Tiny crisp left accent mark + centered monochrome AGL
    cx = W // 2
    draw.rectangle([(cx - bw // 2 - 22, 74), (cx - bw // 2 - 14, 102)], fill=(56, 189, 248, 255))
    draw.text((cx - bw // 2, 70), brand_text, font=f_emblem, fill=(255, 255, 255, 255))

    meta_line = f"AI GAMING LEAGUE  ·  MATCH #3030  ·  {cut.get('model_tag', '')}"
    mb = draw.textbbox((0, 0), meta_line, font=f_submeta)
    draw.text((cx - (mb[2] - mb[0]) // 2, 114), meta_line, font=f_submeta, fill=(148, 163, 184, 255))

    # Thin crisp bottom rule under brand header
    draw.line([(W // 2 - 140, 152), (W // 2 + 140, 152)], fill=(255, 255, 255, 55), width=2)

    # 2. Live Caption Zone (y = 63%..74% = 1210..1420, shifted slightly left of right-rail Likes: center_x=490)
    # Leaves center faces (y=210..1180) and bottom YouTube UI (y=1460..1920) 100% untouched!
    speaker = cut["speaker"]
    stroke_col = SPEAKER_COLORS.get(speaker, (14, 165, 233, 255))
    style = cut.get("style", "normal")
    fill_col = (254, 240, 138, 255) if style in ("hook", "player_hero", "highlight", "finale") else (255, 255, 255, 255)

    safe_cx = 495  # Keeps >= 140px clear of right-side YouTube Like/Comment rail

    # Inline compact speaker identity pill (portrait + name, zero giant lower-third bar)
    f_name = _load_font(23)
    if speaker == "zundamon":
        sp_label = "ずんだもん · 公式解説"
    elif speaker == "metan":
        sp_label = "四国めたん · 公式分析"
    else:
        sp_label = f"{speaker.upper()}  [{cut.get('model_tag', '')}]"

    nb = draw.textbbox((0, 0), sp_label, font=f_name)
    nw = nb[2] - nb[0]
    has_portrait = speaker in PORTRAIT_FILES and (repo_root / PORTRAIT_FILES[speaker]).exists()
    pill_w = nw + (68 if has_portrait else 34)
    pill_h = 44
    px0 = safe_cx - pill_w // 2
    py0 = 1175

    draw.rounded_rectangle([(px0, py0), (px0 + pill_w, py0 + pill_h)], radius=22, fill=(12, 16, 26, 225), outline=stroke_col, width=3)
    if has_portrait:
        p_img = Image.open(repo_root / PORTRAIT_FILES[speaker]).convert("RGBA").resize((34, 34))
        mask = Image.new("L", (34, 34), 0)
        ImageDraw.Draw(mask).ellipse([(0, 0), (34, 34)], fill=255)
        img.paste(p_img, (px0 + 7, py0 + 5), mask)
        draw.text((px0 + 50, py0 + 9), sp_label, font=f_name, fill=(248, 250, 252, 255))
    else:
        draw.ellipse([(px0 + 14, py0 + 15), (px0 + 28, py0 + 29)], fill=stroke_col)
        draw.text((px0 + 36, py0 + 9), sp_label, font=f_name, fill=(248, 250, 252, 255))

    # Double-stroke punchy Japanese caption (1-2 short lines, zero box!)
    f_cap = _load_font(56)
    lines = _wrap_short_lines(cut.get("headline", ""), max_chars=12)[:2]
    cy = 1236
    for ln in lines:
        th = _draw_double_stroke_centered(draw, safe_cx, cy, ln, f_cap, fill=fill_col, inner_stroke=stroke_col)
        cy += th + 18

    # 3. Time-Axis Classified Subtext Reveal (compact high-contrast strip directly below caption, strictly above y=1470)
    if cut.get("thought_reveal"):
        f_th_tag = _load_font(20)
        f_th = _load_font(30)
        ty0 = min(cy + 10, 1365)
        ty1 = min(ty0 + 98, 1465)
        draw.rounded_rectangle([(64, ty0), (924, ty1)], radius=12, fill=(36, 14, 74, 240), outline=(167, 139, 250, 255), width=3)
        draw.text((86, ty0 + 12), f"SUBTEXT // {cut.get('thought_speaker', 'AI')}", font=f_th_tag, fill=(196, 181, 253, 255))
        t_txt = cut["thought_reveal"]
        if len(t_txt) > 25:
            t_txt = t_txt[:24] + "…"
        draw.text((86, ty0 + 44), f"「{t_txt}」", font=f_th, fill=(255, 255, 255, 255))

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

        for cut in sb["cuts"]:
            cid = cut["id"]
            sid = speakers[cut["speaker"]]
            voice_wav = tmp_dir / f"{cid}_voice.wav"
            v_dur = synth_voicevox(cut["voice_text"], sid, float(cut.get("speed", 1.2)), voice_wav)
            pre = float(cut.get("pre_silence", 0.0))
            seg_dur = round(pre + v_dur + 0.14, 3)
            total_dur += seg_dur

            ov_png = tmp_dir / f"{cid}_ov.png"
            render_official_overlay(cut, repo_root, ov_png)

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

        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_paths), encoding="utf-8")
        raw_mp4 = tmp_dir / "raw_concat.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(raw_mp4)],
            check=True,
        )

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
