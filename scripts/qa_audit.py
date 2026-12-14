"""
AGL Unified Pipeline QA Audit CLI (`scripts/qa_audit.py`)

Independent, single-responsibility quality gates for every AGL workflow:
  1. avatar  - Audit 2D VTuber multi-layer RGBA assets & manifest.json
  2. match   - Audit Colab / Engine match JSON logs (schema, lifecycle, telemetry)
  3. video   - Audit Shorts MP4 (ffprobe + ffmpeg ebur128 LUFS/TP) & timeline.json
  4. design  - Lint UI/HTML/TSX files for banned AI Slop anti-patterns (DESIGN.md)

Usage:
  python scripts/qa_audit.py avatar studio/assets/vtuber/lyra
  python scripts/qa_audit.py match  matches/agl_werewolf_s3030.json
  python scripts/qa_audit.py video  matches/agl_official_highlight_s3030_remotion.mp4 --timeline video-editor/src/timeline.json
  python scripts/qa_audit.py design
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent


def _report(section: str, checks: list[tuple[bool, str]]) -> int:
    print(f"\n=== AGL QA AUDIT: {section} ===")
    failed = 0
    for ok, msg in checks:
        tag = "PASS" if ok else "FAIL"
        print(f"  [{tag}] {msg}")
        if not ok:
            failed += 1
    print(f"--- Result: {len(checks) - failed}/{len(checks)} passed ---")
    return 0 if failed == 0 else 1


def audit_avatar(avatar_dir: Path) -> int:
    from PIL import Image
    import numpy as np

    checks: list[tuple[bool, str]] = []
    manifest_path = avatar_dir / "manifest.json"
    if not manifest_path.exists():
        return _report(f"AVATAR ({avatar_dir})", [(False, f"manifest.json not found in {avatar_dir}")])

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    ver = str(manifest.get("schema_version", "1.0"))
    checks.append((ver == "2.0", f"schema_version == '2.0' (actual: {ver})"))

    files: list[tuple[str, str]] = []
    if ver == "2.0":
        for k, v in (manifest.get("layers") or {}).items():
            files.append((f"layer:{k}", v))
        for k, v in (manifest.get("faces") or {}).items():
            files.append((f"face:{k}", v))
        for req in ("back_hair", "body", "front_hair"):
            checks.append((req in (manifest.get("layers") or {}), f"Required v2 layer present: {req}"))
        for req in ("neutral", "blink", "talk"):
            checks.append((req in (manifest.get("faces") or {}), f"Required v2 face present: {req}"))
    else:
        if manifest.get("body"):
            files.append(("body", manifest["body"]))
        for k, v in (manifest.get("heads") or {}).items():
            files.append((f"head:{k}", v))

    expected_size = (manifest.get("width"), manifest.get("height"))
    sizes_ok = True
    rgba_ok = True
    missing: list[str] = []

    for label, fname in files:
        p = avatar_dir / fname
        if not p.exists():
            missing.append(f"{label}={fname}")
            continue
        img = Image.open(p)
        if img.size != expected_size:
            sizes_ok = False
        if img.mode != "RGBA":
            rgba_ok = False
        else:
            alpha = np.array(img)[:, :, 3]
            if float((alpha < 20).mean()) < 0.05:
                rgba_ok = False

    checks.append((len(missing) == 0, f"All {len(files)} manifest PNGs exist (missing: {missing or 'none'})"))
    checks.append((sizes_ok, f"All layers match manifest canvas {expected_size[0]}x{expected_size[1]}"))
    checks.append((rgba_ok, "All layers are true RGBA with transparent background"))

    piv = manifest.get("pivot") or {}
    piv_ok = 0.2 <= float(piv.get("x", 0)) <= 0.8 and 0.2 <= float(piv.get("y", 0)) <= 0.7
    checks.append((piv_ok, f"Neck pivot in anatomical range: ({piv.get('x')}, {piv.get('y')})"))

    return _report(f"AVATAR ({avatar_dir.name})", checks)


def audit_match(match_path: Path) -> int:
    checks: list[tuple[bool, str]] = []
    if not match_path.exists():
        return _report(f"MATCH ({match_path})", [(False, "Match JSON file not found")])

    data = json.loads(match_path.read_text(encoding="utf-8"))
    meta = data.get("metadata") or {}
    players = meta.get("players") or data.get("players") or []
    events = data.get("events") or []
    is_poker = data.get("game") == "nlhe_poker"

    checks.append((bool(data.get("match_id")), f"match_id present: {data.get('match_id')}"))
    checks.append((len(players) >= 2, f"Player count >= 2 (actual: {len(players)})"))
    player_ids = {p.get("agent_id") for p in players if p.get("agent_id")}
    checks.append((len(player_ids) == len(players), f"All player agent_ids unique ({len(player_ids)})"))
    checks.append((len(events) >= 3, f"Events non-empty (actual: {len(events)})"))

    types = [e.get("event_type") for e in events]
    if is_poker:
        checks.append(("hand_start" in types, "Lifecycle contains hand_start"))
        checks.append(("match_end" in types, "Lifecycle contains match_end"))
    else:
        checks.append(("match_start" in types, "Lifecycle contains match_start"))
        checks.append(("match_end" in types, "Lifecycle contains match_end"))

    bad_actors = [
        e.get("actor_id")
        for e in events
        if e.get("actor_id") and e.get("actor_id") not in player_ids and e.get("actor_id") != "system"
    ]
    checks.append((len(bad_actors) == 0, f"All event actor_ids belong to registered players (unknown: {bad_actors[:3]})"))

    if is_poker:
        first_hand_start = next(
            (
                e for e in events
                if e.get("event_type") == "hand_start"
                and isinstance((e.get("public_payload") or {}).get("stacks"), dict)
            ),
            None,
        )
        if first_hand_start is None:
            checks.append((False, "Chip conservation: first hand_start with stacks not found"))
        else:
            init_pub = first_hand_start.get("public_payload") or {}
            initial_total_chips = sum(int(v) for v in init_pub["stacks"].values()) + int(init_pub.get("pot", 0))
            chip_violations: list[str] = []
            for idx, ev in enumerate(events):
                pub = ev.get("public_payload") or {}
                stacks = pub.get("stacks")
                if isinstance(stacks, dict) and stacks:
                    total = sum(int(v) for v in stacks.values()) + int(pub.get("pot", 0))
                    if total != initial_total_chips:
                        chip_violations.append(f"#{idx}({ev.get('event_type')}): {total}!={initial_total_chips}")
            checks.append((
                len(chip_violations) == 0,
                f"Strict chip conservation == {initial_total_chips} across all stack events (violations: {chip_violations[:3] or 'none'})",
            ))

        eq_violations: list[str] = []
        eq_checked = 0
        for idx, ev in enumerate(events):
            pub = ev.get("public_payload") or {}
            equities = pub.get("equities")
            if isinstance(equities, dict) and equities:
                eq_checked += 1
                vals = [float(v) for v in equities.values()]
                out_of_range = [v for v in vals if v < 0.0 or v > 100.0]
                eq_sum = sum(vals)
                if out_of_range or abs(eq_sum - 100.0) > 0.5:
                    eq_violations.append(f"#{idx}({ev.get('event_type')}): sum={eq_sum:.2f}")
        checks.append((
            len(eq_violations) == 0,
            f"Equities in [0, 100] and sum within 100.0 ± 0.5 across {eq_checked} events (violations: {eq_violations[:3] or 'none'})",
        ))

        valid_actions = {"fold", "check", "call", "bet", "raise", "all_in"}
        action_events = [e for e in events if e.get("event_type") == "player_action"]
        bad_actions: list[str] = []
        for idx, ev in enumerate(action_events):
            pub = ev.get("public_payload") or {}
            act = pub.get("action")
            amt = pub.get("amount")
            amt_ok = isinstance(amt, (int, float)) and not isinstance(amt, bool) and amt >= 0
            if act not in valid_actions or not amt_ok:
                bad_actions.append(f"#{idx}: action={act!r}, amount={amt!r}")
        checks.append((
            len(bad_actions) == 0,
            f"All {len(action_events)} player_action events legal with amount >= 0 (violations: {bad_actions[:3] or 'none'})",
        ))
    else:
        speaks = [e for e in events if e.get("event_type") == "speak"]
        empty_speaks = [e for e in speaks if not (e.get("public_payload") or {}).get("message", "").strip()]
        checks.append((len(empty_speaks) == 0, f"Zero empty speak messages across {len(speaks)} utterances"))

        if speaks:
            avg_len = sum(len((e.get("public_payload") or {}).get("message", "")) for e in speaks) / len(speaks)
            checks.append((10 <= avg_len <= 220, f"Average utterance length readable ({avg_len:.1f} chars)"))

    return _report(f"MATCH ({match_path.name})", checks)


def audit_video(mp4_path: Path, timeline_path: Path | None) -> int:
    checks: list[tuple[bool, str]] = []
    if not mp4_path.exists():
        return _report(f"VIDEO ({mp4_path})", [(False, "MP4 file not found")])

    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    checks.append((ffprobe is not None and ffmpeg is not None, "ffprobe & ffmpeg available on PATH"))
    if not ffprobe or not ffmpeg:
        return _report(f"VIDEO ({mp4_path.name})", checks)

    probe = subprocess.run(
        [
            ffprobe, "-v", "error",
            "-show_entries", "format=duration",
            "-show_entries", "stream=width,height,r_frame_rate",
            "-of", "json", str(mp4_path),
        ],
        capture_output=True, text=True, check=False,
    )
    info = json.loads(probe.stdout or "{}")
    dur = float((info.get("format") or {}).get("duration", 0.0))
    vstream = next((s for s in info.get("streams", []) if "width" in s), {})
    w, h = int(vstream.get("width", 0)), int(vstream.get("height", 0))
    checks.append((w == 1080 and h == 1920, f"Resolution == 1080x1920 (actual: {w}x{h})"))
    checks.append((22.0 <= dur <= 34.0, f"Duration in 22.0-34.0s (actual: {dur:.2f}s)"))

    loud = subprocess.run(
        [ffmpeg, "-nostats", "-i", str(mp4_path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    m_i = re.search(r"Integrated loudness:\s*\n\s*I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", loud.stderr)
    m_tp = re.search(r"True peak:\s*\n\s*Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", loud.stderr)
    i_val = float(m_i.group(1)) if m_i else -99.0
    tp_val = float(m_tp.group(1)) if m_tp else 99.0
    checks.append((-14.5 <= i_val <= -13.5, f"Integrated loudness in -14.5..-13.5 LUFS (actual: {i_val:.1f} LUFS)"))
    checks.append((tp_val <= -1.0, f"True Peak <= -1.0 dBTP (actual: {tp_val:.1f} dBFS)"))

    if timeline_path and timeline_path.exists():
        tl = json.loads(timeline_path.read_text(encoding="utf-8"))
        cuts = tl.get("cuts") or []
        fps = int(tl.get("fps", 30))
        long_cuts = [c["id"] for c in cuts if int(c.get("durationInFrames", 0)) > int(fps * 4.5)]
        dup_freezes = [
            f"{cuts[i-1]['id']}->{cuts[i]['id']}"
            for i in range(1, len(cuts))
            if cuts[i].get("freezeFrame") and cuts[i-1].get("freezeFrame") and cuts[i].get("clipSrc") == cuts[i-1].get("clipSrc")
        ]
        checks.append((len(long_cuts) == 0, f"No cuts exceed 4.5s (offenders: {long_cuts or 'none'})"))
        checks.append((len(dup_freezes) == 0, f"Zero consecutive identical frozen clips (offenders: {dup_freezes or 'none'})"))

    return _report(f"VIDEO ({mp4_path.name})", checks)


def audit_design() -> int:
    targets = [
        REPO_ROOT / "studio" / "arena.html",
        REPO_ROOT / "studio" / "tools" / "avatar_inspector.html",
        REPO_ROOT / "src" / "agl" / "broadcast" / "replay_viewer.py",
        REPO_ROOT / "studio" / "js" / "arena" / "arena_core.js",
        REPO_ROOT / "studio" / "js" / "arena" / "arena_app.js",
        REPO_ROOT / "studio" / "js" / "arena" / "poker_table.js",
        REPO_ROOT / "studio" / "js" / "arena" / "seat_avatar.js",
        REPO_ROOT / "video-editor" / "src" / "AGLShorts.tsx",
    ]
    banned_patterns = [
        ("border-left accent bar", re.compile(r"border-left\s*:\s*[3-9]px\s+solid", re.I)),
        ("cyber void #050810/#0b0e14", re.compile(r"#050810|#0b0e14", re.I)),
        ("cyan neon slop #38bdf8/0x38bdf8/0x0ea5e9", re.compile(r"#38bdf8|0x38bdf8|0x0ea5e9", re.I)),
        ("purple slop #7c3aed/#818cf8/0x818cf8", re.compile(r"#7c3aed|#818cf8|0x818cf8", re.I)),
        ("999px pill spam", re.compile(r"border-radius\s*:\s*999px", re.I)),
        ("cheesy MATCH END stamp", re.compile(r"MATCH END")),
        ("NO-LIMIT English stamp", re.compile(r"NO-LIMIT TEXAS HOLD")),
    ]

    checks: list[tuple[bool, str]] = []
    for path in targets:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        rel = path.relative_to(REPO_ROOT)
        hits: list[str] = []
        for label, pat in banned_patterns:
            if pat.search(text):
                hits.append(label)
        checks.append((len(hits) == 0, f"{rel} -> clean (violations: {', '.join(hits) if hits else 'none'})"))

    return _report("DESIGN (AI Slop Lint)", checks)


def main() -> int:
    parser = argparse.ArgumentParser(description="AGL Unified Pipeline QA Audit CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_av = sub.add_parser("avatar", help="Audit 2D VTuber avatar assets")
    p_av.add_argument("path", type=Path)

    p_m = sub.add_parser("match", help="Audit Colab / engine match JSON")
    p_m.add_argument("path", type=Path)

    p_v = sub.add_parser("video", help="Audit rendered Shorts MP4 + timeline")
    p_v.add_argument("path", type=Path)
    p_v.add_argument("--timeline", type=Path, default=None)

    sub.add_parser("design", help="Lint UI/studio files against DESIGN.md AI Slop blacklist")

    args = parser.parse_args()
    if args.cmd == "avatar":
        return audit_avatar(args.path)
    if args.cmd == "match":
        return audit_match(args.path)
    if args.cmd == "video":
        return audit_video(args.path, args.timeline)
    if args.cmd == "design":
        return audit_design()
    return 1


if __name__ == "__main__":
    sys.exit(main())
