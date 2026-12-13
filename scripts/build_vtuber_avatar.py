"""
AGL 2D VTuber Avatar Pipeline (Single Base + Expression Variants -> Frameless Rigged RGBA Layers)

Usage:
    python scripts/build_vtuber_avatar.py studio/assets/vtuber/lyra

Expected input inside <avatar_dir>/raw/:
    base.jpg (or .png)        - required, front-facing bust-up on flat #FF00FF magenta background
    blink.jpg / .png          - optional, eyes closed frame
    confident.jpg / .png      - optional, smirk / raise / all-in frame
    sweat.jpg / .png          - optional, tense / sweat-drop frame
    talk.jpg / .png           - optional, mouth slightly open frame

Outputs inside <avatar_dir>/:
    body.png                  - frameless transparent torso + shoulders + neck
    head_neutral.png          - frameless transparent head (pivots around neck joint)
    head_<expr>.png           - pixel-aligned expression heads (blink, confident, sweat, talk)
    full_neutral.png          - full transparent cutout (for HUD / thumbnails)
    manifest.json             - rig metadata (canvas size, neck pivot, layer filenames)
"""

from __future__ import annotations

import json
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def find_raw_image(raw_dir: Path, stem: str) -> Path | None:
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        p = raw_dir / f"{stem}{ext}"
        if p.exists():
            return p
    return None


def chroma_key_magenta(img: Image.Image) -> Image.Image:
    """
    Border-seeded magenta (#FF00FF) chroma-key with soft edge alpha and magenta despill.
    Guarantees zero pink/white halo against dark broadcast studio backgrounds.
    """
    rgb = np.array(img.convert("RGB"), dtype=np.float32)
    h, w, _ = rgb.shape
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]

    # Magenta score: high when both R and B are strong and G is low
    magenta_score = np.minimum(r, b) - g

    # Seed flood-fill from outer border pixels that are clearly magenta
    is_bg_candidate = (magenta_score > 75.0) & (r > 120.0) & (b > 120.0)
    bg_mask = np.zeros((h, w), dtype=bool)

    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        if is_bg_candidate[0, x]:
            bg_mask[0, x] = True
            q.append((0, x))
        if is_bg_candidate[h - 1, x]:
            bg_mask[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_bg_candidate[y, 0] and not bg_mask[y, 0]:
            bg_mask[y, 0] = True
            q.append((y, 0))
        if is_bg_candidate[y, w - 1] and not bg_mask[y, w - 1]:
            bg_mask[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg_mask[ny, nx] and is_bg_candidate[ny, nx]:
                bg_mask[ny, nx] = True
                q.append((ny, nx))

    # Also catch enclosed magenta pockets (e.g. narrow gaps between arms/torso or hair strands)
    deep_magenta = (magenta_score > 80.0) & (r > 125.0) & (b > 125.0) & (g < 115.0)
    bg_mask |= deep_magenta

    # Compute distance-like edge band around bg_mask (2px dilation) for soft anti-aliasing & despill
    bg_pil = Image.fromarray((bg_mask * 255).astype(np.uint8), mode="L")
    dilated_1 = np.array(bg_pil.filter(ImageFilter.MaxFilter(3)), dtype=np.uint8) > 0
    dilated_2 = np.array(bg_pil.filter(ImageFilter.MaxFilter(5)), dtype=np.uint8) > 0
    edge_band = dilated_2 & (~bg_mask)

    alpha = np.where(bg_mask, 0.0, 255.0).astype(np.float32)

    # Soften edge pixels proportionally to their residual magenta spill
    soft = np.clip((115.0 - magenta_score) / 85.0, 0.0, 1.0) * 255.0
    alpha = np.where(edge_band & (magenta_score > 28.0), np.minimum(alpha, soft), alpha)

    # Erode 1px of very thin fringe where magenta is still dominant
    alpha = np.where(dilated_1 & (magenta_score > 58.0), 0.0, alpha)

    # Magenta despill on boundary pixels so dark outlines stay dark/neutral instead of pink
    despill_zone = edge_band & (magenta_score > 12.0)
    out_rgb = rgb.copy()
    if np.any(despill_zone):
        # Neutralize excess magenta by pulling R and B down toward G/luminance
        avg_dark = np.minimum(g, 0.35 * (r + g + b))
        blend = np.clip((magenta_score - 12.0) / 90.0, 0.0, 0.85)
        out_rgb[:, :, 0] = np.where(despill_zone, r * (1.0 - blend) + avg_dark * blend, r)
        out_rgb[:, :, 2] = np.where(despill_zone, b * (1.0 - blend) + avg_dark * blend, b)

    rgba = np.dstack([
        np.clip(out_rgb[:, :, 0], 0, 255),
        np.clip(out_rgb[:, :, 1], 0, 255),
        np.clip(out_rgb[:, :, 2], 0, 255),
        np.clip(alpha, 0, 255),
    ]).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def compute_crop_box(rgba: Image.Image) -> tuple[int, int, int, int]:
    """Compute a clean bottom-anchored square-ish crop around the opaque character."""
    arr = np.array(rgba)
    alpha = arr[:, :, 3]
    ys, xs = np.where(alpha > 40)
    if len(xs) == 0:
        return (0, 0, rgba.width, rgba.height)

    h, w = alpha.shape
    min_x, max_x = int(xs.min()), int(xs.max())
    min_y, max_y = int(ys.min()), int(ys.max())

    char_h = max_y - min_y + 1
    pad_top = int(char_h * 0.07)
    pad_side = int((max_x - min_x + 1) * 0.14)

    x0 = max(0, min_x - pad_side)
    x1 = min(w, max_x + pad_side)
    y0 = max(0, min_y - pad_top)
    y1 = min(h, max_y + 1)
    return (x0, y0, x1, y1)


def detect_neck_pivot(rgba: Image.Image) -> tuple[int, int]:
    """
    Find the neck joint (pivot_x, pivot_y) by locating the collar/shoulder transition
    where silhouette width expands rapidly below the chin.
    """
    arr = np.array(rgba)
    alpha = arr[:, :, 3] > 80
    h, w = alpha.shape

    row_widths = alpha.sum(axis=1)
    # Character top & bottom
    opaque_rows = np.where(row_widths > 10)[0]
    if len(opaque_rows) == 0:
        return (w // 2, int(h * 0.44))

    top_y = int(opaque_rows[0])
    bot_y = int(opaque_rows[-1])
    span = bot_y - top_y

    # Search in the neck/collar band (34% to 52% down from top of head)
    search_start = top_y + int(span * 0.34)
    search_end = top_y + int(span * 0.50)

    # Shoulder jump: look for minimum width just above shoulders
    band_widths = row_widths[search_start:search_end]
    if len(band_widths) == 0:
        pivot_y = top_y + int(span * 0.42)
    else:
        # Smooth widths slightly and find the neck pinch (local min before shoulders widen)
        pivot_y = search_start + int(np.argmin(band_widths))

    # Horizontal center of character at head/neck
    xs = np.where(alpha[pivot_y])[0]
    pivot_x = int(xs.mean()) if len(xs) > 0 else w // 2
    return (pivot_x, pivot_y)


def split_body_and_head(rgba: Image.Image, pivot_x: int, pivot_y: int) -> tuple[Image.Image, Image.Image]:
    """
    Split a clean cutout into:
    - body.png: torso/shoulders + smooth collar/neck region (extends slightly upward behind head)
    - head.png: head + hair with a soft feathered lower boundary around the neck/shoulders
    """
    arr = np.array(rgba, dtype=np.float32)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]

    # Curved cut line: slightly lower in the center (for chin/front hair locks), higher on shoulders
    dx_norm = (xx - pivot_x) / max(w * 0.28, 1.0)
    cut_y = pivot_y + 18.0 - (dx_norm ** 2) * 26.0
    cut_y = np.clip(cut_y, pivot_y - 38.0, pivot_y + 24.0)

    # Soft 14px feather so rotation around neck pivot blends seamlessly
    feather = 14.0
    head_weight = np.clip((cut_y - yy) / feather + 0.5, 0.0, 1.0)

    # Body extends slightly ABOVE the cut line inside the neck column so head tilt never reveals a gap
    body_cut_y = cut_y - 16.0
    body_weight = np.clip((yy - body_cut_y) / feather + 0.5, 0.0, 1.0)

    head_arr = arr.copy()
    head_arr[:, :, 3] = arr[:, :, 3] * head_weight

    body_arr = arr.copy()
    body_arr[:, :, 3] = arr[:, :, 3] * body_weight

    return (
        Image.fromarray(np.clip(body_arr, 0, 255).astype(np.uint8), mode="RGBA"),
        Image.fromarray(np.clip(head_arr, 0, 255).astype(np.uint8), mode="RGBA"),
    )


def ensure_rgba_transparent(img: Image.Image) -> Image.Image:
    """Preserve native RGBA transparency; if opaque white-bg image, flood-fill remove white border."""
    rgba = img.convert("RGBA")
    arr = np.array(rgba, dtype=np.float32)
    alpha = arr[:, :, 3]
    if float((alpha < 20).mean()) > 0.05:
        return rgba

    # Fallback: border-seeded near-white removal for accidental opaque exports
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    is_white = (r > 242) & (g > 242) & (b > 242)
    h, w = is_white.shape
    bg_mask = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        if is_white[0, x]:
            bg_mask[0, x] = True
            q.append((0, x))
        if is_white[h - 1, x]:
            bg_mask[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_white[y, 0] and not bg_mask[y, 0]:
            bg_mask[y, 0] = True
            q.append((y, 0))
        if is_white[y, w - 1] and not bg_mask[y, w - 1]:
            bg_mask[y, w - 1] = True
            q.append((y, w - 1))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg_mask[ny, nx] and is_white[ny, nx]:
                bg_mask[ny, nx] = True
                q.append((ny, nx))
    arr[:, :, 3] = np.where(bg_mask, 0.0, 255.0)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")


def remove_duplicate_neck_stub(face_base: Image.Image) -> np.ndarray:
    """
    Detect the duplicate neck stub hanging below the dark jawline outline in face_base.png.
    Returns a boolean mask (True = pixel belongs to the duplicate neck stub to erase).
    Body.png already owns the full shaded neck, so face layers must end cleanly at the chin.
    """
    arr = np.array(face_base.convert("RGBA"), dtype=np.float32)
    h, w, _ = arr.shape
    alpha = arr[:, :, 3] > 30
    ys, xs = np.where(alpha)
    if len(xs) == 0:
        return np.zeros((h, w), dtype=bool)

    top_y, bot_y = int(ys.min()), int(ys.max())
    cx = int(xs.mean())
    span = max(bot_y - top_y, 1)
    min_cut_y = top_y + int(span * 0.72)  # Never touch anything above the lower jaw/cheeks

    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    # Dark jawline contour acts as a watertight barrier
    is_outline = alpha & (luma < 120.0)

    # Seed from opaque non-outline pixels near the bottom of the neck stub
    neck_mask = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for sy in range(max(min_cut_y, bot_y - 12), bot_y + 1):
        for sx in range(max(0, cx - 25), min(w, cx + 26)):
            if alpha[sy, sx] and not is_outline[sy, sx] and not neck_mask[sy, sx]:
                neck_mask[sy, sx] = True
                q.append((sy, sx))

    while q:
        cy, cx_ = q.popleft()
        for ny, nx in ((cy - 1, cx_), (cy + 1, cx_), (cy, cx_ - 1), (cy, cx_ + 1)):
            if min_cut_y <= ny < h and 0 <= nx < w and not neck_mask[ny, nx]:
                if alpha[ny, nx] and not is_outline[ny, nx]:
                    neck_mask[ny, nx] = True
                    q.append((ny, nx))

    # Also erase the vertical left/right side-outlines of the neck stub (strictly below jaw corners)
    # Any outline pixel whose horizontal neighbor is neck_mask and is NOT above chin tip
    neck_ys, _ = np.where(neck_mask)
    if len(neck_ys) > 0:
        # Dilate horizontally by 3px so the vertical neck side lines are cleanly removed,
        # while keeping the upper jawline outline intact!
        horiz_dilated = neck_mask.copy()
        for shift in (1, 2, 3):
            horiz_dilated[:, shift:] |= neck_mask[:, :-shift]
            horiz_dilated[:, :-shift] |= neck_mask[:, shift:]
        # Only remove side outlines that sit below the top of the neck region (+3px margin)
        neck_top = int(neck_ys.min()) + 3
        side_outlines = horiz_dilated & is_outline
        side_outlines[:neck_top, :] = False
        neck_mask |= side_outlines

    return neck_mask


def build_vtuber_avatar_v2(avatar_dir: Path, target_height: int = 1024) -> Path:
    """
    Build v2.0 multi-layer Live2D-style VTuber assets from Nano Banana 3 RGBA parts in <avatar_dir>/parts/.
    Preserves pixel-exact alignment across back_hair, body, face expressions, eyes, and front_hair.
    """
    parts_dir = avatar_dir / "parts"
    print(f"[VTuber Pipeline v2] Processing multi-layer parts for {avatar_dir.name}...")

    part_keys = [
        "base",
        "back_hair",
        "body",
        "face_base",
        "front_hair",
        "face_blink",
        "face_talk",
        "face_confident",
        "face_sweat",
        "eyes_sclera",
        "eyes_pupil",
    ]
    loaded: dict[str, Image.Image] = {}
    ref_size: tuple[int, int] | None = None

    for key in part_keys:
        p = find_raw_image(parts_dir, key)
        if not p:
            continue
        img = ensure_rgba_transparent(Image.open(p))
        if ref_size is None:
            ref_size = img.size
        elif img.size != ref_size:
            img = img.resize(ref_size, Image.Resampling.LANCZOS)
        loaded[key] = img

    for req in ("body", "face_base"):
        if req not in loaded:
            raise FileNotFoundError(f"Required v2 part '{req}.png' not found in {parts_dir}")

    assert ref_size is not None
    # Compute shared tight bottom-anchored crop box across all structural layers
    union_alpha = np.zeros((ref_size[1], ref_size[0]), dtype=np.uint8)
    for key in ("base", "back_hair", "body", "face_base", "front_hair"):
        if key in loaded:
            union_alpha = np.maximum(union_alpha, np.array(loaded[key])[:, :, 3])

    union_img = Image.fromarray(np.dstack([union_alpha, union_alpha, union_alpha, union_alpha]), mode="RGBA")
    crop_box = compute_crop_box(union_img)
    crop_w = crop_box[2] - crop_box[0]
    crop_h = crop_box[3] - crop_box[1]
    scale = target_height / max(crop_h, 1)
    out_w = max(64, int(round(crop_w * scale)))
    out_h = target_height

    normalized: dict[str, Image.Image] = {}
    for key, img in loaded.items():
        norm = img.crop(crop_box).resize((out_w, out_h), Image.Resampling.LANCZOS)
        normalized[key] = norm

    # Save full composite preview (prefer base.png, otherwise alpha-composite layers)
    if "base" in normalized:
        normalized["base"].save(avatar_dir / "full_neutral.png")
    else:
        comp = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
        for k in ("back_hair", "body", "face_base", "front_hair"):
            if k in normalized:
                comp = Image.alpha_composite(comp, normalized[k])
        comp.save(avatar_dir / "full_neutral.png")

    # Save each normalized layer
    layers_manifest: dict[str, str] = {}
    for k in ("back_hair", "body", "front_hair", "eyes_sclera", "eyes_pupil"):
        if k in normalized:
            out_name = f"{k}.png"
            normalized[k].save(avatar_dir / out_name)
            layers_manifest[k] = out_name
            print(f"  Saved layer: {out_name}")

    # Cleanly remove duplicate neck stub below jawline from all face_* layers (body.png owns the neck)
    neck_stub_mask = remove_duplicate_neck_stub(normalized["face_base"])
    erased_px = int(neck_stub_mask.sum())
    if erased_px > 0:
        print(f"  Trimmed duplicate neck stub from face layers ({erased_px} px)")
        for part_key in ("face_base", "face_blink", "face_talk", "face_confident", "face_sweat"):
            if part_key in normalized:
                farr = np.array(normalized[part_key])
                farr[neck_stub_mask, 3] = 0
                normalized[part_key] = Image.fromarray(farr, mode="RGBA")

    faces_manifest: dict[str, str] = {}
    face_map = {
        "neutral": "face_base",
        "blink": "face_blink",
        "talk": "face_talk",
        "confident": "face_confident",
        "sweat": "face_sweat",
    }
    for expr_key, part_key in face_map.items():
        if part_key in normalized:
            out_name = f"{part_key}.png"
            normalized[part_key].save(avatar_dir / out_name)
            faces_manifest[expr_key] = out_name
            print(f"  Saved face:  {out_name} ({expr_key})")

    # Anatomical neck pivot & crown hair pivot from face_base alpha
    face_alpha = np.array(normalized["face_base"])[:, :, 3] > 60
    fys, fxs = np.where(face_alpha)
    if len(fxs) > 0:
        face_cx = float(fxs.mean())
        face_top = float(fys.min())
        face_bot = float(fys.max())
        face_h = max(face_bot - face_top, 1.0)
        pivot_x = face_cx
        pivot_y = face_bot - face_h * 0.08
        hair_pivot_x = face_cx
        hair_pivot_y = face_top + face_h * 0.12
    else:
        pivot_x, pivot_y = out_w * 0.5, out_h * 0.40
        hair_pivot_x, hair_pivot_y = out_w * 0.5, out_h * 0.14

    # Optional eye travel bounds from eyes_sclera
    eye_bounds = {"max_offset_x": 0.011, "max_offset_y": 0.006}
    if "eyes_sclera" in normalized:
        sc_alpha = np.array(normalized["eyes_sclera"])[:, :, 3] > 40
        sys_, sxs = np.where(sc_alpha)
        if len(sxs) > 0:
            eye_h = max(float(sys_.max() - sys_.min()), 4.0)
            eye_bounds = {
                "max_offset_x": round(min(0.014, (eye_h * 0.42) / out_w), 4),
                "max_offset_y": round(min(0.008, (eye_h * 0.24) / out_h), 4),
            }

    manifest = {
        "schema_version": "2.0",
        "id": avatar_dir.name,
        "width": out_w,
        "height": out_h,
        "aspect": round(out_w / out_h, 4),
        "pivot": {
            "x": round(pivot_x / out_w, 4),
            "y": round(pivot_y / out_h, 4),
        },
        "hair_pivot": {
            "x": round(hair_pivot_x / out_w, 4),
            "y": round(hair_pivot_y / out_h, 4),
        },
        "eye_bounds": eye_bounds,
        "full": "full_neutral.png",
        "body": layers_manifest.get("body", "body.png"),
        "layers": layers_manifest,
        "faces": faces_manifest,
    }
    manifest_path = avatar_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"  Canvas: {out_w}x{out_h}, neck pivot: ({pivot_x:.1f}, {pivot_y:.1f}), hair pivot: ({hair_pivot_x:.1f}, {hair_pivot_y:.1f})")
    print(f"  Wrote {manifest_path} (schema v2.0)")
    return manifest_path


def build_vtuber_avatar(avatar_dir: Path, target_height: int = 1024) -> Path:
    if (avatar_dir / "parts").is_dir():
        return build_vtuber_avatar_v2(avatar_dir, target_height=target_height)
    raw_dir = avatar_dir / "raw"
    base_path = find_raw_image(raw_dir, "base")
    if not base_path:
        raise FileNotFoundError(f"Base image not found in {raw_dir} (expected base.jpg or base.png)")

    print(f"[VTuber Pipeline] Processing {avatar_dir.name} from {base_path.name}...")
    base_rgba = chroma_key_magenta(Image.open(base_path))
    crop_box = compute_crop_box(base_rgba)

    cropped_base = base_rgba.crop(crop_box)
    scale = target_height / max(cropped_base.height, 1)
    out_w = max(64, int(round(cropped_base.width * scale)))
    out_h = target_height

    norm_base = cropped_base.resize((out_w, out_h), Image.Resampling.LANCZOS)
    pivot_x, pivot_y = detect_neck_pivot(norm_base)
    print(f"  Canvas: {out_w}x{out_h}, detected neck pivot: ({pivot_x}, {pivot_y})")

    norm_base.save(avatar_dir / "full_neutral.png")
    body_img, head_neutral = split_body_and_head(norm_base, pivot_x, pivot_y)
    body_img.save(avatar_dir / "body.png")
    head_neutral.save(avatar_dir / "head_neutral.png")

    heads_manifest = {"neutral": "head_neutral.png"}

    for expr in ("blink", "confident", "sweat", "talk"):
        expr_path = find_raw_image(raw_dir, expr)
        if not expr_path:
            continue
        expr_img = Image.open(expr_path)
        if expr_img.size != base_rgba.size:
            expr_img = expr_img.resize(base_rgba.size, Image.Resampling.LANCZOS)
        expr_rgba = chroma_key_magenta(expr_img)
        expr_norm = expr_rgba.crop(crop_box).resize((out_w, out_h), Image.Resampling.LANCZOS)
        _, head_expr = split_body_and_head(expr_norm, pivot_x, pivot_y)
        out_name = f"head_{expr}.png"
        head_expr.save(avatar_dir / out_name)
        heads_manifest[expr] = out_name
        print(f"  Generated {out_name}")

    manifest = {
        "schema_version": "1.0",
        "id": avatar_dir.name,
        "width": out_w,
        "height": out_h,
        "aspect": round(out_w / out_h, 4),
        "pivot": {
            "x": round(pivot_x / out_w, 4),
            "y": round(pivot_y / out_h, 4),
        },
        "body": "body.png",
        "full": "full_neutral.png",
        "heads": heads_manifest,
    }
    manifest_path = avatar_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"  Wrote {manifest_path}")
    return manifest_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/build_vtuber_avatar.py <avatar_dir>")
        sys.exit(1)
    build_vtuber_avatar(Path(sys.argv[1]))
