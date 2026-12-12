"""Capture 9:16 (1080x1920) WebGL 3D tabletop studio clips for AGL Shorts.

Drives ``http://127.0.0.1:<port>/studio/`` deterministically via ``window.aglStudio``
with a manual 30fps simulation clock so every clip is silky-smooth 1080x1920 H.264
with zero dropped frames or WebM compression artifacts.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[3]


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


def _server_is_up(port: int) -> bool:
    url = f"http://127.0.0.1:{port}/studio/"
    try:
        with urllib.request.urlopen(url, timeout=2.0) as resp:
            return resp.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _ensure_http_server(port: int) -> ThreadingHTTPServer | None:
    if _server_is_up(port):
        return None
    handler = functools.partial(_QuietHandler, directory=str(REPO_ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    for _ in range(30):
        if _server_is_up(port):
            return server
        time.sleep(0.1)
    server.shutdown()
    raise RuntimeError(f"Failed to start local HTTP server on port {port}")


def _estimate_duration(cut: dict, min_duration: float, max_duration: float) -> float:
    if "duration" in cut and cut["duration"]:
        return float(cut["duration"])
    voice_text = str(cut.get("voice_text") or "")
    # Generous headroom over Japanese TTS (+10-12% rate) so composer trims cleanly without looping
    est = len(voice_text) / 4.0 + 1.4
    return round(max(min_duration, min(max_duration, est)), 2)


def _launch_browser(playwright):
    launch_args = [
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--use-gl=angle",
        "--autoplay-policy=no-user-gesture-required",
    ]
    for channel in ("chrome", "msedge", None):
        try:
            kwargs = {"headless": True, "args": launch_args}
            if channel:
                kwargs["channel"] = channel
            return playwright.chromium.launch(**kwargs)
        except Exception:
            continue
    raise RuntimeError("Could not launch Chrome, Edge, or Playwright Chromium.")


def _capture_batch(
    batch: list[dict],
    match_rel: str,
    output_dir_str: str,
    port: int,
    fps: int,
    min_duration: float,
    max_duration: float,
) -> list[dict]:
    from playwright.sync_api import sync_playwright

    output_dir = Path(output_dir_str)
    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []

    match_param = urllib.parse.quote(f"../{match_rel.lstrip('/')}", safe="/.")
    studio_url = (
        f"http://127.0.0.1:{port}/studio/"
        f"?match={match_param}&mode=25d&aspect=9:16&subtitles=off&rec=1&mute=1&secrets=1"
    )

    with sync_playwright() as p:
        browser = _launch_browser(p)
        context = browser.new_context(
            viewport={"width": 540, "height": 960},
            device_scale_factor=2,
        )
        page = context.new_page()
        page.goto(studio_url, wait_until="networkidle", timeout=30000)
        page.wait_for_function("window.aglStudio && window.aglStudio.ready", timeout=20000)
        page.evaluate("() => { window.aglStudio.setManualClock(true); }")
        # Warm up WebGL shaders & textures
        page.evaluate("() => { for (let i = 0; i < 6; i++) window.aglStudio.step(1/30); }")

        for item in batch:
            cut = item["cut"]
            repeat_prev = item["repeat_prev"]
            cut_id = cut["id"]
            event_index = int(cut["event_index"])
            freeze_frame = bool(cut.get("freeze_frame", False))
            duration = _estimate_duration(cut, min_duration, max_duration)
            total_frames = max(1, int(round(duration * fps)))
            out_path = output_dir / f"{cut_id}.mp4"

            t0 = time.perf_counter()
            if freeze_frame:
                page.evaluate(
                    """(idx) => {
                        window.aglStudio.hideCutIn();
                        window.aglStudio.jumpTo(idx, { triggerEffects: false });
                        for (let i = 0; i < 28; i++) window.aglStudio.step(1 / 30);
                    }""",
                    event_index,
                )
                step_dt = 0.006  # Dramatic slow-motion bullet-time hold
                hide_cutin_frame = -1
            elif repeat_prev:
                page.evaluate(
                    """(idx) => {
                        window.aglStudio.hideCutIn();
                        window.aglStudio.jumpTo(idx, { triggerEffects: false });
                        for (let i = 0; i < 36; i++) window.aglStudio.step(1 / 30);
                    }""",
                    event_index,
                )
                step_dt = 1.0 / fps
                hide_cutin_frame = -1
            else:
                # Start from slightly zoomed/neighbor camera state so sweep-in feels dynamic
                page.evaluate(
                    """(idx) => {
                        window.aglStudio.hideCutIn();
                        window.aglStudio.jumpTo(idx, { triggerEffects: true });
                    }""",
                    event_index,
                )
                step_dt = 1.0 / fps
                hide_cutin_frame = int(round(fps * 1.15))

            ffmpeg_cmd = [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-f",
                "image2pipe",
                "-vcodec",
                "mjpeg",
                "-r",
                str(fps),
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "18",
                "-preset",
                "fast",
                "-movflags",
                "+faststart",
                str(out_path),
            ]
            proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            assert proc.stdin is not None
            try:
                for frame_idx in range(total_frames):
                    if frame_idx == hide_cutin_frame:
                        page.evaluate("() => window.aglStudio.hideCutIn()")
                    page.evaluate("(dt) => window.aglStudio.step(dt)", step_dt)
                    jpg = page.screenshot(type="jpeg", quality=92)
                    proc.stdin.write(jpg)
                proc.stdin.close()
                stderr_bytes = proc.stderr.read() if proc.stderr else b""
                ret = proc.wait()
                if ret != 0:
                    raise RuntimeError(
                        f"ffmpeg failed for {cut_id} (code {ret}): {stderr_bytes.decode('utf-8', 'replace')}"
                    )
            finally:
                if proc.poll() is None:
                    proc.kill()

            elapsed = time.perf_counter() - t0
            results.append(
                {
                    "id": cut_id,
                    "event_index": event_index,
                    "duration": duration,
                    "frames": total_frames,
                    "freeze_frame": freeze_frame,
                    "path": str(out_path),
                    "capture_sec": round(elapsed, 2),
                }
            )
            print(
                f"[capture] {cut_id} (event={event_index}, {'freeze' if freeze_frame else 'live'}) "
                f"-> {total_frames}f ({duration:.2f}s) in {elapsed:.1f}s",
                flush=True,
            )

        context.close()
        browser.close()

    return results


def _probe_clip(path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,duration",
        "-of",
        "json",
        str(path),
    ]
    out = subprocess.check_output(cmd, text=True)
    data = json.loads(out)
    streams = data.get("streams", [])
    if not streams:
        raise RuntimeError(f"No video stream in {path}")
    s = streams[0]
    return {
        "codec": s.get("codec_name"),
        "width": int(s.get("width", 0)),
        "height": int(s.get("height", 0)),
        "fps": s.get("r_frame_rate"),
        "duration": round(float(s.get("duration", 0.0)), 2),
        "bytes": path.stat().st_size,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture 9:16 AGL 3D studio clips.")
    parser.add_argument(
        "--storyboard",
        default=str(REPO_ROOT / "matches" / "s3030_shorts_storyboard.json"),
        help="Path to shorts storyboard JSON",
    )
    parser.add_argument(
        "--output-dir",
        default=str(REPO_ROOT / "matches" / "clips_s3030"),
        help="Output directory for MP4 clips",
    )
    parser.add_argument("--port", type=int, default=8765, help="Local studio HTTP port")
    parser.add_argument("--fps", type=int, default=30, help="Target video FPS")
    parser.add_argument("--workers", type=int, default=3, help="Parallel Playwright worker count")
    parser.add_argument("--min-duration", type=float, default=4.5, help="Min clip duration (sec)")
    parser.add_argument("--max-duration", type=float, default=9.5, help="Max clip duration (sec)")
    parser.add_argument("--only", nargs="*", help="Optional list of cut IDs to capture")
    args = parser.parse_args()

    storyboard_path = Path(args.storyboard)
    storyboard = json.loads(storyboard_path.read_text(encoding="utf-8"))
    match_rel = storyboard.get("match_json", "matches/agl_werewolf_s3030.json")
    cuts = storyboard["cuts"]

    work_items = []
    prev_ev = None
    for cut in cuts:
        ev_idx = int(cut["event_index"])
        repeat_prev = prev_ev is not None and ev_idx == prev_ev
        prev_ev = ev_idx
        if args.only and cut["id"] not in args.only:
            continue
        work_items.append({"cut": cut, "repeat_prev": repeat_prev})

    if not work_items:
        print("No cuts to capture.", file=sys.stderr)
        sys.exit(1)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    server = _ensure_http_server(args.port)
    t_start = time.perf_counter()
    try:
        num_workers = max(1, min(args.workers, len(work_items)))
        batches: list[list[dict]] = [[] for _ in range(num_workers)]
        for i, item in enumerate(work_items):
            batches[i % num_workers].append(item)

        all_results: list[dict] = []
        if num_workers == 1:
            all_results = _capture_batch(
                batches[0],
                match_rel,
                str(output_dir),
                args.port,
                args.fps,
                args.min_duration,
                args.max_duration,
            )
        else:
            with ProcessPoolExecutor(max_workers=num_workers) as pool:
                futs = [
                    pool.submit(
                        _capture_batch,
                        b,
                        match_rel,
                        str(output_dir),
                        args.port,
                        args.fps,
                        args.min_duration,
                        args.max_duration,
                    )
                    for b in batches
                ]
                for fut in as_completed(futs):
                    all_results.extend(fut.result())
    finally:
        if server is not None:
            server.shutdown()

    # Verify all generated clips via ffprobe
    all_results.sort(key=lambda r: r["id"])
    print("\n=== Clip Verification ===")
    for r in all_results:
        p = Path(r["path"])
        info = _probe_clip(p)
        if info["width"] != 1080 or info["height"] != 1920 or info["bytes"] < 10_000:
            raise RuntimeError(f"Invalid clip {p}: {info}")
        print(
            f"  OK {r['id']}.mp4 | {info['width']}x{info['height']} {info['codec']} "
            f"{info['fps']}fps | {info['duration']:.2f}s | {info['bytes']//1024} KB"
        )
    print(f"Done: {len(all_results)} clips captured in {time.perf_counter() - t_start:.1f}s.")


if __name__ == "__main__":
    main()
