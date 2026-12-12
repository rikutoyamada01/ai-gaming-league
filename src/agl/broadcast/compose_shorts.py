"""Compose a polished 9:16 (1080x1920, 30fps) YouTube Shorts MP4 for AGL.

Pipeline:
1. Read storyboard JSON (e.g. matches/s3030_shorts_storyboard.json).
2. Synthesize distinct Japanese neural voices via `edge-tts`, trim dead air,
   and apply speaker-specific EQ/loudness shaping via FFmpeg.
3. Generate procedural stereo SFX (`impact`, `chime`, `pop`, `token`, `fanfare`)
   and a continuous suspense/lo-fi BGM track in pure Python + NumPy, ducked
   smoothly under voices (~12%).
4. Render crisp Japanese Shorts captions + top badge + purple inner-thought
   reveal cards via Pillow RGBA PNGs strictly inside YouTube Shorts safe zones.
5. Composite each 3D studio video clip with its overlay (loop/trim/freeze to
   exact frame-locked voice duration + snappy 0.18s jet-cut padding), concat
   all cuts, and mux with the mastered stereo audio track into H.264 + AAC MP4.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import subprocess
import sys
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Video / Audio broadcast constants
WIDTH = 1080
HEIGHT = 1920
FPS = 30
SAMPLE_RATE = 48000

# YouTube Shorts Safe Zones (1080x1920)
SAFE_LEFT = 56
SAFE_RIGHT_MARGIN = 152  # >= 140px to avoid Like / Comment / Share icons
SAFE_RIGHT = WIDTH - SAFE_RIGHT_MARGIN  # 928
SAFE_WIDTH = SAFE_RIGHT - SAFE_LEFT  # 872
SAFE_CENTER_X = SAFE_LEFT + SAFE_WIDTH // 2  # 492
SAFE_BOTTOM_MARGIN = 340  # >= 320px to avoid channel/caption UI
SAFE_BOTTOM_Y = HEIGHT - SAFE_BOTTOM_MARGIN  # 1580
TOP_BADGE_Y = 140


@dataclass(frozen=True)
class VoicePreset:
    voice: str
    rate: str
    pitch: str
    eq_filter: str
    label: str
    badge_color: tuple[int, int, int]


VOICE_PRESETS: dict[str, VoicePreset] = {
    "host_a": VoicePreset(
        voice="ja-JP-NanamiNeural",
        rate="+16%",
        pitch="+2Hz",
        eq_filter="highpass=f=90,equalizer=f=3000:width_type=o:width=1.4:g=2.0",
        label="実況",
        badge_color=(56, 189, 248),  # cyan
    ),
    "host_b": VoicePreset(
        voice="ja-JP-KeitaNeural",
        rate="+15%",
        pitch="-4Hz",
        eq_filter="highpass=f=85,equalizer=f=2400:width_type=o:width=1.4:g=1.8",
        label="解説",
        badge_color=(250, 204, 21),  # gold
    ),
    "vega": VoicePreset(
        voice="ja-JP-KeitaNeural",
        rate="+4%",
        pitch="+6Hz",
        eq_filter="highpass=f=100,equalizer=f=2800:width_type=o:width=1.5:g=3.0,aecho=0.8:0.88:18:0.12",
        label="Vega",
        badge_color=(96, 165, 250),  # blue
    ),
    "draco": VoicePreset(
        voice="ja-JP-KeitaNeural",
        rate="+4%",
        pitch="-16Hz",
        eq_filter="highpass=f=70,lowshelf=f=220:g=4.5,equalizer=f=1800:width_type=o:width=1.2:g=1.5,aecho=0.8:0.88:22:0.14",
        label="Draco",
        badge_color=(244, 63, 94),  # crimson
    ),
    "kestrel": VoicePreset(
        voice="ja-JP-KeitaNeural",
        rate="+8%",
        pitch="+6Hz",
        eq_filter="highpass=f=110,equalizer=f=3200:width_type=o:width=1.4:g=2.5",
        label="Kestrel",
        badge_color=(52, 211, 153),  # emerald
    ),
    "lyra": VoicePreset(
        voice="ja-JP-NanamiNeural",
        rate="+5%",
        pitch="-4Hz",
        eq_filter="highpass=f=95,equalizer=f=2200:width_type=o:width=1.4:g=2.0,aecho=0.8:0.88:16:0.10",
        label="Lyra",
        badge_color=(244, 63, 94),
    ),
    "cygni": VoicePreset(
        voice="ja-JP-NanamiNeural",
        rate="+2%",
        pitch="+8Hz",
        eq_filter="highpass=f=110,equalizer=f=3600:width_type=o:width=1.5:g=2.2",
        label="Cygni",
        badge_color=(192, 132, 252),  # lavender
    ),
    "orion": VoicePreset(
        voice="ja-JP-KeitaNeural",
        rate="+6%",
        pitch="+2Hz",
        eq_filter="highpass=f=90,equalizer=f=2600:width_type=o:width=1.4:g=1.8",
        label="Orion",
        badge_color=(148, 163, 184),
    ),
}


def get_voice_preset(speaker: str) -> VoicePreset:
    key = (speaker or "host_a").strip().lower()
    if key in VOICE_PRESETS:
        return VOICE_PRESETS[key]
    # Fallback for any other speaker name
    is_female = (sum(ord(c) for c in key) % 2) == 0
    return VoicePreset(
        voice="ja-JP-NanamiNeural" if is_female else "ja-JP-KeitaNeural",
        rate="+6%",
        pitch="+0Hz",
        eq_filter="highpass=f=90",
        label=speaker.strip() or "AI",
        badge_color=(148, 163, 184),
    )


def run_cmd(cmd: list[str], desc: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"{desc} failed (exit {proc.returncode}):\n"
            f"CMD: {' '.join(cmd)}\n"
            f"STDERR:\n{proc.stderr[-1500:]}"
        )
    return proc


def probe_duration(path: Path) -> float:
    proc = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        f"ffprobe duration for {path.name}",
    )
    val = proc.stdout.strip()
    return float(val) if val else 0.0


# ---------------------------------------------------------------------------
# Font discovery & Pillow typography helpers
# ---------------------------------------------------------------------------

def find_japanese_bold_font() -> str:
    candidates = [
        r"C:\Windows\Fonts\YuGothB.ttc",
        r"C:\Windows\Fonts\meiryob.ttc",
        r"C:\Windows\Fonts\BIZ-UDGothicB.ttc",
        r"C:\Windows\Fonts\msgothic.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ]
    for p in candidates:
        if Path(p).exists():
            return p
    raise FileNotFoundError("No Japanese bold font found on system.")


def load_font(font_path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(font_path, size=size, index=0)


def measure_text(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, stroke_width: int = 0
) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def wrap_japanese_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
    max_lines: int = 3,
) -> list[str]:
    """Wrap Japanese prose while keeping ASCII words (like Kestrel/Cygni) intact."""
    import re

    raw_paragraphs = text.replace("\r\n", "\n").split("\n")
    lines: list[str] = []
    for para in raw_paragraphs:
        para = para.strip()
        if not para:
            continue
        # Tokenize ASCII alphanumeric runs as single tokens, CJK/other as single chars
        tokens = re.findall(r"[A-Za-z0-9._-]+|.", para)
        cur = ""
        for tok in tokens:
            trial = cur + tok
            w, _ = measure_text(draw, trial, font)
            if w <= max_width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = tok.lstrip() if tok.isspace() else tok
                if len(lines) >= max_lines:
                    break
        if cur and len(lines) < max_lines:
            lines.append(cur)
        if len(lines) >= max_lines:
            break

    full_joined = "".join(p.strip() for p in raw_paragraphs if p.strip())
    kept_joined = "".join(lines)
    if len(kept_joined) < len(full_joined) and lines:
        last = lines[-1]
        while last and measure_text(draw, last + "…", font)[0] > max_width:
            last = last[:-1]
        lines[-1] = (last or "") + "…"
    return lines


def draw_rounded_box(
    img: Image.Image,
    xy: tuple[int, int, int, int],
    radius: int,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
    outline_width: int = 0,
    shadow_offset: tuple[int, int] = (0, 8),
    shadow_blur: int = 16,
    shadow_alpha: int = 120,
) -> None:
    """Draw a rounded rectangle with a soft drop shadow onto an RGBA image."""
    x0, y0, x1, y1 = xy
    if shadow_alpha > 0:
        shadow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow_layer)
        sx, sy = shadow_offset
        sd.rounded_rectangle(
            (x0 + sx, y0 + sy, x1 + sx, y1 + sy),
            radius=radius,
            fill=(0, 0, 0, shadow_alpha),
        )
        shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
        img.alpha_composite(shadow_layer)

    box_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(box_layer)
    bd.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=radius,
        fill=fill,
        outline=outline,
        width=outline_width,
    )
    img.alpha_composite(box_layer)


def draw_bold_outlined_text(
    img: Image.Image,
    pos: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    stroke_fill: tuple[int, int, int, int],
    stroke_width: int = 8,
    shadow_offset: tuple[int, int] = (0, 6),
    anchor: str = "mm",
) -> None:
    """Draw crisp bold text with dark drop shadow and thick outline."""
    shadow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    sx, sy = shadow_offset
    sd.text(
        (pos[0] + sx, pos[1] + sy),
        text,
        font=font,
        fill=(0, 0, 0, 175),
        stroke_width=stroke_width + 2,
        stroke_fill=(0, 0, 0, 175),
        anchor=anchor,
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=5))
    img.alpha_composite(shadow_layer)

    draw = ImageDraw.Draw(img)
    draw.text(
        pos,
        text,
        font=font,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=stroke_fill,
        anchor=anchor,
    )


def render_cut_overlay(
    cut: dict[str, Any],
    font_path: str,
    out_png: Path,
) -> Path:
    """Render a 1080x1920 transparent RGBA overlay PNG for a single cut."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Top minimal esports badge: `AGL // AI人狼` at y ~ 140
    badge_font = load_font(font_path, 30)
    badge_text = "AGL // AI人狼"
    bw, bh = measure_text(draw, badge_text, badge_font)
    pad_x, pad_y = 26, 13
    dot_space = 24
    bx0 = SAFE_LEFT
    by0 = TOP_BADGE_Y
    bx1 = bx0 + pad_x * 2 + dot_space + bw
    by1 = by0 + pad_y * 2 + bh
    draw_rounded_box(
        img,
        (bx0, by0, bx1, by1),
        radius=26,
        fill=(10, 15, 28, 195),
        outline=(56, 189, 248, 175),
        outline_width=2,
        shadow_offset=(0, 4),
        shadow_blur=10,
        shadow_alpha=110,
    )
    draw = ImageDraw.Draw(img)
    # Glowing cyan status dot
    dot_cx = bx0 + pad_x + 7
    dot_cy = (by0 + by1) // 2
    draw.ellipse((dot_cx - 7, dot_cy - 7, dot_cx + 7, dot_cy + 7), fill=(56, 242, 255, 255))
    draw.text(
        (bx0 + pad_x + dot_space, (by0 + by1) // 2),
        badge_text,
        font=badge_font,
        fill=(248, 250, 252, 255),
        anchor="lm",
    )

    thought_text = (cut.get("thought_reveal") or "").strip()
    thought_speaker = (cut.get("thought_speaker") or "").strip()
    caption_text = (cut.get("overlay_caption") or "").strip()
    caption_style = (cut.get("caption_style") or "normal").strip().lower()
    speaker = (cut.get("speaker") or "host_a").strip()
    preset = get_voice_preset(speaker)

    # 2. Inner-Thought Reveal purple card (if present)
    # Place inside center-lower safe band: y ~ 980..1230 when caption is also present,
    # or y ~ 1150..1450 if caption is absent.
    caption_top_min = 1190
    if thought_text:
        card_x0 = SAFE_LEFT
        card_x1 = SAFE_RIGHT
        card_inner_w = (card_x1 - card_x0) - 64

        header_font = load_font(font_path, 28)
        body_font = load_font(font_path, 40)
        body_lines = wrap_japanese_text(draw, thought_text, body_font, card_inner_w, max_lines=3)
        if len(body_lines) >= 3:
            body_font = load_font(font_path, 35)
            body_lines = wrap_japanese_text(draw, thought_text, body_font, card_inner_w, max_lines=3)

        line_h = int(body_font.size * 1.38)
        header_h = 46
        card_h = 26 + header_h + 18 + len(body_lines) * line_h + 26

        if caption_text:
            card_y0 = max(940, 1235 - card_h)
            card_y1 = card_y0 + card_h
            caption_top_min = card_y1 + 38
        else:
            card_y0 = 1220
            card_y1 = min(SAFE_BOTTOM_Y - 20, card_y0 + card_h)

        # Purple comic/esports card background
        draw_rounded_box(
            img,
            (card_x0, card_y0, card_x1, card_y1),
            radius=24,
            fill=(26, 13, 54, 232),
            outline=(168, 85, 247, 255),
            outline_width=4,
            shadow_offset=(0, 10),
            shadow_blur=20,
            shadow_alpha=165,
        )

        # Header pill inside card
        header_label = f"非公開の本音 // {thought_speaker}" if thought_speaker else "非公開の本音"
        hw, _ = measure_text(draw, header_label, header_font)
        hx0 = card_x0 + 28
        hy0 = card_y0 + 20
        hx1 = min(card_x1 - 28, hx0 + hw + 38)
        hy1 = hy0 + header_h
        draw_rounded_box(
            img,
            (hx0, hy0, hx1, hy1),
            radius=14,
            fill=(147, 51, 234, 245),
            outline=(216, 180, 254, 220),
            outline_width=2,
            shadow_offset=(0, 0),
            shadow_blur=0,
            shadow_alpha=0,
        )
        draw = ImageDraw.Draw(img)
        draw.text(
            (hx0 + 19, (hy0 + hy1) // 2),
            header_label,
            font=header_font,
            fill=(255, 255, 255, 255),
            anchor="lm",
        )

        # Thought text lines
        ty = hy1 + 22
        for line in body_lines:
            draw.text(
                (card_x0 + 32, ty),
                line,
                font=body_font,
                fill=(245, 240, 255, 255),
                stroke_width=2,
                stroke_fill=(15, 6, 36, 220),
                anchor="lt",
            )
            ty += line_h

    # 3. Main Punchy Shorts Caption (strictly inside y ~ 1180..1540, x in [56..928])
    if caption_text:
        style_palette: dict[str, dict[str, Any]] = {
            "hook": {
                "fill": (255, 228, 56, 255),       # electric yellow-gold
                "stroke": (12, 10, 24, 255),
                "accent": (239, 68, 68, 235),      # crimson pop accent
                "base_size": 70,
                "stroke_w": 10,
                "bg_fill": (12, 10, 24, 150),
            },
            "danger": {
                "fill": (255, 245, 245, 255),
                "stroke": (110, 12, 28, 255),
                "accent": (244, 63, 94, 240),
                "base_size": 64,
                "stroke_w": 10,
                "bg_fill": (64, 10, 24, 175),
            },
            "highlight": {
                "fill": (103, 245, 255, 255),      # bright esports cyan
                "stroke": (8, 20, 42, 255),
                "accent": (56, 189, 248, 235),
                "base_size": 64,
                "stroke_w": 10,
                "bg_fill": (8, 22, 42, 165),
            },
            "normal": {
                "fill": (255, 255, 255, 255),
                "stroke": (15, 23, 42, 255),
                "accent": (*preset.badge_color, 235),
                "base_size": 60,
                "stroke_w": 9,
                "bg_fill": (10, 16, 30, 145),
            },
        }
        st = style_palette.get(caption_style, style_palette["normal"])

        raw_lines = [ln.strip() for ln in caption_text.replace("\r\n", "\n").split("\n") if ln.strip()]
        if not raw_lines:
            raw_lines = [caption_text]

        # Fit font size so every line sits cleanly within SAFE_WIDTH - 48
        max_line_px = SAFE_WIDTH - 56
        font_size = st["base_size"]
        cap_font = load_font(font_path, font_size)
        while font_size > 38:
            cap_font = load_font(font_path, font_size)
            widest = max(measure_text(draw, ln, cap_font, stroke_width=st["stroke_w"])[0] for ln in raw_lines)
            if widest <= max_line_px:
                break
            font_size -= 3

        line_spacing = int(font_size * 1.28)
        total_text_h = line_spacing * len(raw_lines)
        widest_line = max(measure_text(draw, ln, cap_font, stroke_width=st["stroke_w"])[0] for ln in raw_lines)

        # Position vertically inside the safe band (y ~ 1180..1530)
        if thought_text:
            box_y0 = caption_top_min
        else:
            # Center around y = 1340
            box_y0 = 1340 - (total_text_h // 2) - 22

        box_h = total_text_h + 44
        if box_y0 + box_h > SAFE_BOTTOM_Y - 12:
            box_y0 = SAFE_BOTTOM_Y - 12 - box_h

        box_w = min(SAFE_WIDTH, widest_line + 64)
        box_x0 = SAFE_CENTER_X - box_w // 2
        box_x1 = box_x0 + box_w
        box_y1 = box_y0 + box_h

        # Subtle dark pill backdrop for effortless readability over 3D scene
        draw_rounded_box(
            img,
            (box_x0, box_y0, box_x1, box_y1),
            radius=22,
            fill=st["bg_fill"],
            outline=st["accent"],
            outline_width=3 if caption_style in ("hook", "danger", "highlight") else 2,
            shadow_offset=(0, 8),
            shadow_blur=14,
            shadow_alpha=125,
        )

        # Small speaker chip anchored at top-left of caption pill (except hook)
        if caption_style != "hook":
            tag_font = load_font(font_path, 24)
            tag_label = preset.label
            tw, th = measure_text(draw, tag_label, tag_font)
            tx0 = box_x0 + 18
            ty1 = box_y0 + 10
            ty0 = ty1 - (th + 14)
            tx1 = tx0 + tw + 26
            draw_rounded_box(
                img,
                (tx0, ty0, tx1, ty1),
                radius=10,
                fill=(*preset.badge_color, 240),
                outline=(15, 23, 42, 220),
                outline_width=2,
                shadow_offset=(0, 2),
                shadow_blur=4,
                shadow_alpha=90,
            )
            draw = ImageDraw.Draw(img)
            # Dark text on bright pills, white on dark pills
            lum = 0.299 * preset.badge_color[0] + 0.587 * preset.badge_color[1] + 0.114 * preset.badge_color[2]
            tag_text_col = (12, 16, 28, 255) if lum > 150 else (255, 255, 255, 255)
            draw.text(
                ((tx0 + tx1) // 2, (ty0 + ty1) // 2),
                tag_label,
                font=tag_font,
                fill=tag_text_col,
                anchor="mm",
            )

        # Draw each caption line centered inside the pill
        cur_y = box_y0 + 22 + line_spacing // 2
        for ln in raw_lines:
            draw_bold_outlined_text(
                img,
                (SAFE_CENTER_X, cur_y),
                ln,
                cap_font,
                fill=st["fill"],
                stroke_fill=st["stroke"],
                stroke_width=st["stroke_w"],
                shadow_offset=(0, 6),
                anchor="mm",
            )
            cur_y += line_spacing

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, format="PNG")
    return out_png


# ---------------------------------------------------------------------------
# Procedural Stereo SFX & Suspense Lo-Fi BGM (pure Python + NumPy)
# ---------------------------------------------------------------------------

def _write_stereo_wav(path: Path, stereo: np.ndarray, sample_rate: int = SAMPLE_RATE) -> Path:
    clipped = np.clip(stereo, -0.98, 0.98)
    pcm = (clipped * 32767.0).astype(np.int16)
    interleaved = np.empty((pcm.shape[0] * 2,), dtype=np.int16)
    interleaved[0::2] = pcm[:, 0]
    interleaved[1::2] = pcm[:, 1]
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(interleaved.tobytes())
    return path


def _read_stereo_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        n_ch = wf.getnchannels()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if n_ch == 1:
        return np.stack([data, data], axis=1)
    return data.reshape(-1, n_ch)[:, :2]


def _one_pole_lowpass(sig: np.ndarray, cutoff_hz: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    alpha = math.exp(-2.0 * math.pi * cutoff_hz / sr)
    out = np.empty_like(sig)
    prev = 0.0
    b = 1.0 - alpha
    for i in range(len(sig)):
        prev = b * sig[i] + alpha * prev
        out[i] = prev
    return out


def generate_sfx_array(kind: str, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Return a stereo float32 array for the requested procedural SFX."""
    kind = (kind or "none").strip().lower()
    if kind == "none":
        return np.zeros((1, 2), dtype=np.float32)

    rng = np.random.default_rng(seed=abs(hash(kind)) % (2**31))

    if kind == "impact":
        dur = 0.42
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        # Sub-bass pitch drop 130Hz -> 36Hz
        freq = 36.0 + 94.0 * np.exp(-t * 18.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        sub = np.sin(phase) * np.exp(-t * 6.5)
        # Mid punch
        punch = np.sin(2.0 * np.pi * 190.0 * t) * np.exp(-t * 28.0) * 0.45
        # Filtered noise burst
        noise = rng.normal(0, 1, size=t.shape).astype(np.float32)
        noise = _one_pole_lowpass(noise, 1400.0, sr) * np.exp(-t * 22.0) * 0.45
        mono = (sub * 0.85 + punch + noise) * 0.65
        return np.stack([mono, mono], axis=1)

    if kind == "chime":
        dur = 0.55
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        env1 = np.minimum(t / 0.008, 1.0) * np.exp(-t * 6.5)
        env2 = np.where(t > 0.06, np.minimum((t - 0.06) / 0.008, 1.0) * np.exp(-(t - 0.06) * 5.8), 0.0)
        n1 = (np.sin(2 * np.pi * 659.25 * t) + 0.35 * np.sin(2 * np.pi * 1318.5 * t)) * env1
        n2 = (np.sin(2 * np.pi * 987.77 * t) + 0.30 * np.sin(2 * np.pi * 1975.5 * t)) * env2
        left = (n1 * 0.55 + n2 * 0.45) * 0.38
        right = (n1 * 0.45 + n2 * 0.55) * 0.38
        return np.stack([left, right], axis=1).astype(np.float32)

    if kind == "pop":
        dur = 0.12
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        freq = 260.0 + 480.0 * (1.0 - np.exp(-t * 35.0))
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        env = np.minimum(t / 0.005, 1.0) * np.exp(-t * 32.0)
        mono = np.sin(phase) * env * 0.42
        return np.stack([mono, mono], axis=1).astype(np.float32)

    if kind == "token":
        dur = 0.14
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        click = (
            np.sin(2 * np.pi * 980.0 * t) * np.exp(-t * 55.0) * 0.55
            + np.sin(2 * np.pi * 2240.0 * t) * np.exp(-t * 85.0) * 0.35
        )
        noise = rng.normal(0, 1, size=t.shape).astype(np.float32) * np.exp(-t * 110.0) * 0.25
        mono = (click + noise) * 0.50
        return np.stack([mono, mono], axis=1).astype(np.float32)

    if kind == "fanfare":
        dur = 0.85
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        # Dramatic D minor 9 esports synth stab + sub
        freqs = [146.83, 293.66, 349.23, 440.0, 523.25, 659.25]
        env = np.minimum(t / 0.02, 1.0) * np.exp(-t * 2.8)
        chord = np.zeros_like(t)
        for i, f in enumerate(freqs):
            detune = 1.0 + (0.002 if i % 2 == 0 else -0.002)
            # Soft saw-like tone using 3 harmonics
            voice = (
                np.sin(2 * np.pi * f * detune * t)
                + 0.35 * np.sin(2 * np.pi * 2 * f * detune * t)
                + 0.15 * np.sin(2 * np.pi * 3 * f * detune * t)
            )
            chord += voice / len(freqs)
        sub = np.sin(2 * np.pi * 73.42 * t) * np.exp(-t * 3.5) * 0.45
        left = (chord * env * 0.65 + sub * 0.45) * 0.50
        right = (chord * env * 0.62 + sub * 0.45) * 0.50
        return np.stack([left, right], axis=1).astype(np.float32)

    return np.zeros((1, 2), dtype=np.float32)


def generate_suspense_bgm(total_sec: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Generate a clean, rhythmic, low-mid-friendly suspense/lo-fi stereo BGM."""
    n_samples = int(math.ceil(total_sec * sr))
    t = np.arange(n_samples, dtype=np.float32) / sr

    bpm = 104.0
    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0  # 8th notes
    bar_sec = beat_sec * 4.0

    # 4-bar D minor progression: Dm7 -> Bbmaj7 -> C6 -> Asus4
    bass_roots = [73.42, 58.27, 65.41, 55.00]  # D2, Bb1, C2, A1
    pad_chords = [
        [293.66, 349.23, 440.00],  # Dm
        [233.08, 293.66, 349.23],  # Bb
        [261.63, 329.63, 392.00],  # C
        [220.00, 293.66, 329.63],  # Asus4
    ]

    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    # 1. Warm pulsing sub-bass + soft pad chords per bar
    n_bars = int(math.ceil(total_sec / bar_sec))
    for bar_idx in range(n_bars):
        start_s = int(bar_idx * bar_sec * sr)
        end_s = min(n_samples, int((bar_idx + 1) * bar_sec * sr))
        if start_s >= n_samples:
            break
        lt = np.arange(end_s - start_s, dtype=np.float32) / sr
        prog = bar_idx % 4

        # Warm pulsing bass
        root = bass_roots[prog]
        pulse = 0.65 + 0.35 * np.sin(2 * np.pi * (lt / beat_sec))
        bass = (np.sin(2 * np.pi * root * lt) + 0.25 * np.sin(2 * np.pi * root * 2 * lt)) * pulse * 0.34

        # Soft lo-fi pad chord (kept warm below 800Hz so speech stays crystal clear)
        pad_env = np.minimum(lt / 0.18, 1.0) * np.minimum((bar_sec - lt) / 0.22, 1.0).clip(0.0, 1.0)
        pad_l = np.zeros_like(lt)
        pad_r = np.zeros_like(lt)
        for ci, freq in enumerate(pad_chords[prog]):
            pad_l += np.sin(2 * np.pi * freq * 0.9985 * lt + ci) * 0.11
            pad_r += np.sin(2 * np.pi * freq * 1.0015 * lt + ci * 1.3) * 0.11
        pad_l *= pad_env
        pad_r *= pad_env

        left[start_s:end_s] += bass + pad_l
        right[start_s:end_s] += bass + pad_r

    # 2. Tight lo-fi kick + crisp soft hi-hat on 8th-note grid
    rng = np.random.default_rng(3030)
    n_steps = int(math.ceil(total_sec / step_sec))
    kick_len = int(0.18 * sr)
    kt = np.arange(kick_len, dtype=np.float32) / sr
    k_freq = 46.0 + 78.0 * np.exp(-kt * 28.0)
    kick_wave = np.sin(2 * np.pi * np.cumsum(k_freq) / sr) * np.exp(-kt * 16.0) * 0.42

    hat_len = int(0.045 * sr)
    ht = np.arange(hat_len, dtype=np.float32) / sr
    hat_noise = rng.normal(0, 1, size=hat_len).astype(np.float32)
    # High-pass feel via first difference
    hat_hp = np.diff(hat_noise, prepend=0.0)
    hat_wave = hat_hp * np.exp(-ht * 95.0) * 0.08

    for step in range(n_steps):
        pos = int(step * step_sec * sr)
        in_bar = step % 8
        # Kick on beats 1 and 3 (steps 0, 4) plus subtle syncopation on step 6
        if in_bar in (0, 4, 6):
            gain = 1.0 if in_bar in (0, 4) else 0.55
            end = min(n_samples, pos + kick_len)
            seg = kick_wave[: end - pos] * gain
            left[pos:end] += seg
            right[pos:end] += seg
        # Soft hi-hat tick on off-beats
        if in_bar % 2 == 1:
            end = min(n_samples, pos + hat_len)
            seg = hat_wave[: end - pos]
            left[pos:end] += seg * 0.9
            right[pos:end] += seg * 1.1

    # Smooth fade-in (0.3s) and fade-out (0.6s)
    fade_in = min(int(0.30 * sr), n_samples)
    fade_out = min(int(0.60 * sr), n_samples)
    if fade_in > 0:
        ramp = np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
        left[:fade_in] *= ramp
        right[:fade_in] *= ramp
    if fade_out > 0:
        ramp = np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
        left[-fade_out:] *= ramp
        right[-fade_out:] *= ramp

    stereo = np.stack([left, right], axis=1)
    peak = float(np.max(np.abs(stereo))) or 1.0
    stereo = stereo / peak
    return stereo.astype(np.float32)


# ---------------------------------------------------------------------------
# Edge-TTS Synthesis & Voice Processing
# ---------------------------------------------------------------------------

async def _synth_one_tts(text: str, preset: VoicePreset, out_mp3: Path, sem: asyncio.Semaphore) -> None:
    async with sem:
        last_err: Exception | None = None
        for attempt in range(3):
            try:
                comm = edge_tts.Communicate(
                    text=text,
                    voice=preset.voice,
                    rate=preset.rate,
                    pitch=preset.pitch,
                )
                await comm.save(str(out_mp3))
                if out_mp3.exists() and out_mp3.stat().st_size > 200:
                    return
            except Exception as exc:
                last_err = exc
                await asyncio.sleep(0.6 * (attempt + 1))
        raise RuntimeError(f"edge-tts failed for '{text[:24]}...': {last_err}")


async def synthesize_all_voices(cuts: list[dict[str, Any]], work_dir: Path) -> list[Path]:
    tts_dir = work_dir / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(4)
    tasks = []
    raw_paths: list[Path] = []

    for idx, cut in enumerate(cuts):
        cut_id = cut.get("id") or f"cut_{idx + 1:02d}"
        text = (cut.get("voice_text") or "").strip()
        preset = get_voice_preset(cut.get("speaker") or "host_a")
        mp3_path = tts_dir / f"{cut_id}_raw.mp3"
        raw_paths.append(mp3_path)
        if text:
            tasks.append(_synth_one_tts(text, preset, mp3_path, sem))

    if tasks:
        await asyncio.gather(*tasks)
    return raw_paths


def process_voice_wav(raw_mp3: Path, preset: VoicePreset, out_wav: Path) -> tuple[np.ndarray, float]:
    """Convert raw MP3 to 48kHz stereo WAV, trim dead air, apply EQ & normalize."""
    if not raw_mp3.exists() or raw_mp3.stat().st_size < 200:
        silence = np.zeros((int(1.2 * SAMPLE_RATE), 2), dtype=np.float32)
        _write_stereo_wav(out_wav, silence)
        return silence, 1.2

    af = (
        f"{preset.eq_filter},"
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-45dB,"
        "areverse,"
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-45dB,"
        "areverse"
    )
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(raw_mp3),
            "-af",
            af,
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        f"process voice {raw_mp3.name}",
    )

    arr = _read_stereo_wav(out_wav)
    if arr.shape[0] < int(0.15 * SAMPLE_RATE):
        # Fallback if silenceremove stripped too aggressively
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(raw_mp3),
                "-af",
                preset.eq_filter,
                "-ar",
                str(SAMPLE_RATE),
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(out_wav),
            ],
            f"fallback process voice {raw_mp3.name}",
        )
        arr = _read_stereo_wav(out_wav)

    # RMS + peak normalization for broadcast clarity
    rms = float(np.sqrt(np.mean(arr**2))) + 1e-7
    target_rms = 0.22  # ~ -13 dBFS
    gain = min(target_rms / rms, 3.5)
    arr = arr * gain
    peak = float(np.max(np.abs(arr))) + 1e-7
    if peak > 0.88:
        arr = arr * (0.88 / peak)

    # Tiny 12ms fade-in/out to prevent clicks
    fade = min(int(0.012 * SAMPLE_RATE), arr.shape[0] // 4)
    if fade > 0:
        arr[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
        arr[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]

    _write_stereo_wav(out_wav, arr)
    return arr.astype(np.float32), arr.shape[0] / float(SAMPLE_RATE)


# ---------------------------------------------------------------------------
# Per-cut Video Compositing & Final Master Mux
# ---------------------------------------------------------------------------

def render_cut_video(
    clip_path: Path,
    overlay_png: Path,
    out_mp4: Path,
    duration_sec: float,
    has_thought: bool,
    freeze_frame: bool,
) -> Path:
    """Composite 3D clip + RGBA overlay into an exact-duration 1080x1920 30fps MP4."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    clip_dur = probe_duration(clip_path) if clip_path.exists() else 0.0

    # Base scale/crop/fps normalization
    base_vf = (
        f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        f"fps={FPS},setsar=1"
    )
    if has_thought:
        # Dim and cool-desaturate video slightly so purple inner-thought card pops
        base_vf += ",eq=brightness=-0.16:contrast=1.06:saturation=0.72"

    cmd = ["ffmpeg", "-y", "-v", "error"]
    if freeze_frame and 0.05 < clip_dur < 1.0:
        # Only clone a single frame if the source clip is a tiny still;
        # otherwise preserve any bullet-time slow-mo rendered by capture_studio.
        seek_t = min(0.45, clip_dur * 0.35)
        cmd += ["-ss", f"{seek_t:.3f}", "-i", str(clip_path), "-i", str(overlay_png)]
        filter_complex = (
            f"[0:v]{base_vf},trim=end_frame=1,tpad=stop_mode=clone:stop_duration={duration_sec:.4f},"
            f"trim=duration={duration_sec:.4f},setpts=PTS-STARTPTS[bg];"
            f"[bg][1:v]overlay=0:0:format=auto[vout]"
        )
    else:
        # Loop seamlessly if source clip is shorter than target duration
        cmd += ["-stream_loop", "-1", "-i", str(clip_path), "-i", str(overlay_png)]
        filter_complex = (
            f"[0:v]{base_vf},trim=duration={duration_sec:.4f},setpts=PTS-STARTPTS[bg];"
            f"[bg][1:v]overlay=0:0:format=auto[vout]"
        )

    cmd += [
        "-filter_complex",
        filter_complex,
        "-map",
        "[vout]",
        "-t",
        f"{duration_sec:.4f}",
        "-r",
        str(FPS),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(out_mp4),
    ]
    run_cmd(cmd, f"render cut video {out_mp4.name}")
    return out_mp4


def compose_shorts(
    storyboard_path: Path,
    clips_dir: Path,
    output_mp4: Path,
    work_dir: Path,
    pad_sec: float = 0.18,
    bgm_ducked_level: float = 0.12,
    prep_only: bool = False,
) -> dict[str, Any]:
    storyboard = json.loads(storyboard_path.read_text(encoding="utf-8"))
    cuts: list[dict[str, Any]] = storyboard["cuts"]
    if not cuts:
        raise ValueError(f"Storyboard {storyboard_path} has no cuts.")

    work_dir.mkdir(parents=True, exist_ok=True)
    font_path = find_japanese_bold_font()
    print(f"[compose_shorts] Storyboard: {storyboard_path.name} ({len(cuts)} cuts) | Font: {Path(font_path).name}")

    # 1. Synthesize all voices in parallel
    print("[compose_shorts] Step 1/5: Synthesizing Japanese neural voices (edge-tts)...")
    raw_mp3s = asyncio.run(synthesize_all_voices(cuts, work_dir))

    # 2. Process voices & compute exact frame-locked cut durations
    print("[compose_shorts] Step 2/5: Processing voices and computing frame-locked timing...")
    voice_arrays: list[np.ndarray] = []
    cut_durations: list[float] = []
    cut_starts: list[float] = []
    cur_frames = 0

    for idx, (cut, raw_mp3) in enumerate(zip(cuts, raw_mp3s)):
        cut_id = cut.get("id") or f"cut_{idx + 1:02d}"
        preset = get_voice_preset(cut.get("speaker") or "host_a")
        wav_path = work_dir / "tts" / f"{cut_id}_clean.wav"
        arr, vdur = process_voice_wav(raw_mp3, preset, wav_path)
        target_dur = max(1.0, vdur + pad_sec)
        n_frames = max(1, int(round(target_dur * FPS)))
        exact_dur = n_frames / float(FPS)

        cut_starts.append(cur_frames / float(FPS))
        cut_durations.append(exact_dur)
        voice_arrays.append(arr)
        cur_frames += n_frames
        print(f"  - {cut_id} [{cut.get('speaker')}] voice={vdur:.2f}s -> cut={exact_dur:.2f}s (sfx={cut.get('sfx', 'none')})")

    total_sec = cur_frames / float(FPS)
    print(f"[compose_shorts] Total frame-locked duration: {total_sec:.2f}s ({cur_frames} frames @ {FPS}fps)")

    # 3. Master continuous stereo audio timeline (Voices + SFX + Ducked BGM)
    print("[compose_shorts] Step 3/5: Mixing Voices + procedural SFX + ducked suspense BGM...")
    total_samples = int(round(total_sec * SAMPLE_RATE))
    voice_bus = np.zeros((total_samples, 2), dtype=np.float32)
    sfx_bus = np.zeros((total_samples, 2), dtype=np.float32)
    sfx_cache: dict[str, np.ndarray] = {}

    for idx, cut in enumerate(cuts):
        start_sample = int(round(cut_starts[idx] * SAMPLE_RATE))
        # Place voice slightly offset by 0.04s after cut boundary for snappy breath
        v_start = min(total_samples - 1, start_sample + int(0.04 * SAMPLE_RATE))
        v_arr = voice_arrays[idx]
        v_end = min(total_samples, v_start + v_arr.shape[0])
        if v_end > v_start:
            voice_bus[v_start:v_end] += v_arr[: v_end - v_start]

        sfx_kind = (cut.get("sfx") or "none").strip().lower()
        if sfx_kind != "none":
            if sfx_kind not in sfx_cache:
                sfx_cache[sfx_kind] = generate_sfx_array(sfx_kind, SAMPLE_RATE)
            s_arr = sfx_cache[sfx_kind]
            s_end = min(total_samples, start_sample + s_arr.shape[0])
            if s_end > start_sample:
                sfx_bus[start_sample:s_end] += s_arr[: s_end - start_sample]

    bgm_raw = generate_suspense_bgm(total_sec, SAMPLE_RATE)[:total_samples]

    # Smooth voice-activity ducking envelope: ~12% under voices, ~20% in tiny gaps
    voice_mono = np.max(np.abs(voice_bus), axis=1)
    win = int(0.08 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    env = np.convolve(voice_mono, kernel, mode="same")
    duck_factor = np.where(env > 0.015, bgm_ducked_level, bgm_ducked_level * 1.55).astype(np.float32)
    # Smooth ducking curve so there's zero pumping
    smooth_win = int(0.12 * SAMPLE_RATE)
    duck_smooth = np.convolve(duck_factor, np.ones(smooth_win, dtype=np.float32) / smooth_win, mode="same")

    master = voice_bus + sfx_bus * 0.72 + bgm_raw * duck_smooth[:, None]
    # Gentle soft-clip limiter to guarantee zero digital clipping
    peak = float(np.max(np.abs(master))) or 1.0
    if peak > 0.94:
        master = np.tanh(master * (0.94 / peak) * 1.15) / math.tanh(1.15) * 0.94

    master_wav = work_dir / "master_audio.wav"
    _write_stereo_wav(master_wav, master, SAMPLE_RATE)

    # 4. Render Pillow overlays & composite per-cut video segments
    print("[compose_shorts] Step 4/5: Rendering RGBA caption overlays & compositing 9:16 video clips...")
    overlay_dir = work_dir / "overlays"
    seg_dir = work_dir / "segments"
    seg_paths: list[Path] = []

    for idx, cut in enumerate(cuts):
        cut_id = cut.get("id") or f"cut_{idx + 1:02d}"
        overlay_png = overlay_dir / f"{cut_id}_overlay.png"
        render_cut_overlay(cut, font_path, overlay_png)

        if prep_only:
            continue

        clip_path = clips_dir / f"{cut_id}.mp4"
        if not clip_path.exists():
            raise FileNotFoundError(f"Missing 3D studio clip for {cut_id}: {clip_path}")

        seg_mp4 = seg_dir / f"{cut_id}_comp.mp4"
        has_thought = bool((cut.get("thought_reveal") or "").strip())
        freeze_frame = bool(cut.get("freeze_frame", False))
        render_cut_video(
            clip_path=clip_path,
            overlay_png=overlay_png,
            out_mp4=seg_mp4,
            duration_sec=cut_durations[idx],
            has_thought=has_thought,
            freeze_frame=freeze_frame,
        )
        seg_paths.append(seg_mp4)

    if prep_only:
        print(f"[compose_shorts] PREP-ONLY DONE! Master audio + {len(cuts)} overlays ready ({total_sec:.2f}s).")
        return {
            "output": None,
            "duration_sec": round(total_sec, 2),
            "cuts": len(cuts),
            "cut_starts": [round(x, 2) for x in cut_starts],
            "cut_durations": [round(x, 2) for x in cut_durations],
        }

    # 5. Concat video segments + mux master stereo audio into final Shorts MP4
    print("[compose_shorts] Step 5/5: Concatenating cuts and muxing final H.264 + AAC Shorts MP4...")
    concat_txt = work_dir / "concat.txt"
    concat_lines = [f"file '{p.resolve().as_posix()}'" for p in seg_paths]
    concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-i",
            str(master_wav),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            "-shortest",
            str(output_mp4),
        ],
        "final concat and mux",
    )

    out_dur = probe_duration(output_mp4)
    print(f"[compose_shorts] DONE! Output: {output_mp4} ({out_dur:.2f}s, {output_mp4.stat().st_size / (1024*1024):.2f} MB)")
    return {
        "output": str(output_mp4),
        "duration_sec": round(out_dur, 2),
        "cuts": len(cuts),
        "cut_starts": [round(x, 2) for x in cut_starts],
        "cut_durations": [round(x, 2) for x in cut_durations],
    }


def main() -> int:
    repo_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description="Compose AGL 9:16 YouTube Shorts MP4.")
    parser.add_argument(
        "--storyboard",
        type=Path,
        default=repo_root / "matches" / "s3030_shorts_storyboard.json",
    )
    parser.add_argument(
        "--clips-dir",
        type=Path,
        default=repo_root / "matches" / "clips_s3030",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=repo_root / "matches" / "agl_werewolf_s3030_shorts.mp4",
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=repo_root / "matches" / "_shorts_build_s3030",
    )
    parser.add_argument("--pad-sec", type=float, default=0.18)
    parser.add_argument("--prep-only", action="store_true", help="Synthesize TTS, mix audio, and render overlays only.")
    args = parser.parse_args()

    compose_shorts(
        storyboard_path=args.storyboard,
        clips_dir=args.clips_dir,
        output_mp4=args.output,
        work_dir=args.work_dir,
        pad_sec=args.pad_sec,
        prep_only=args.prep_only,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
