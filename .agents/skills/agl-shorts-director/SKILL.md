---
name: agl-shorts-director
description: Directs, audits, and produces official AI Gaming League (AGL) YouTube Shorts using Three.js studio capture, VOICEVOX TTS, Remotion 4, and ffmpeg mastering. Use when authoring Shorts storyboards, tuning 3D studio cameras or capture scripts, modifying Remotion compositions (AGLShorts.tsx), fixing audio loudness or subtitles, or verifying rendered Shorts quality.
---

# AGL Shorts Director

Production directive and quality-gate skill for automated, zero-click official AGL YouTube Shorts (`1080x1920`, `30fps` or `60fps`).

For complete pixel coordinates, camera math, code templates, and audio specs, read [SHORTS_PRODUCTION_MANUAL.md](../../../docs/SHORTS_PRODUCTION_MANUAL.md).

## Standard Production Workflow

Execute in strict sequence. Do not skip Step 6.

1. **Author Tight Storyboard (`matches/<match>_official_highlight.json`)**
   - Target total duration: **22–32s** (`660–960` frames at 30fps). Hard cap: `34s`.
   - Structure: `Hook (0.0–1.5s)` -> `Setup (1.5–7.0s)` -> `Twist/Betrayal (7.0–16.0s)` -> `Climax/Last Words (16.0–25.0s)` -> `Loop Bridge (25.0–28.0s)`.
   - Never narrate facts already visible in cards or HUD ("代読み"禁止). Cut filler commentary.
   - Use `[[gold:...]]` or `[[danger:...]]` markup on 1–2 punch words per headline.

2. **Capture Clean 3D Studio Footage (`studio/` + `src/agl/broadcast/capture_studio.py`)**
   - Pass `?hud=off&subtitles=off&rec=1&mute=1` (and hide `.phase-tag` and `.turn-counter` in `rec-mode` / `hud=off` so zero corner HUD bleeds behind Remotion headers).
   - Default to **16:9 native capture (`1920x1080`)** for multi-player table context (Mode A Sandwich), or use **corrected 9:16 close-up** (`target.y = 0.72` on `1.37m` standees, never `1.2`) for solo dramatic beats (Mode B).
   - Pre-step `window.aglStudio.step()` before frame 0 until camera lerp settles (`>= 45` steps), so cut openings do not snap awkwardly.
   - Never assign the exact same static/frozen `clipSrc` to two consecutive cuts unless camera angle, scale, or framing visibly changes (`scale 1.0 -> 1.12` or wide -> close-up).

3. **Synthesize Expressive VOICEVOX + Curated Audio Assets**
   - Query `GET http://127.0.0.1:50021/speakers` dynamically and map character emotions (`excited`, `angry`, `sad`, `whisper`, `normal`) to non-neutral styles when available.
   - Tune `speedScale` (`1.12–1.30`), `intonationScale` (`1.15–1.35`), and `pitchScale` (`±0.03`).
   - Extract word/phrase durations from `/audio_query` `accent_phrases` into `timeline.json` for active-word caption highlighting.
   - Load real royalty-free WAV/MP3 BGM (`124–132 BPM`) and multi-layered SFX from `video-editor/public/audio/`. **Never synthesize BGM or SFX with `math.sin()` waves.**

4. **Export Bundle & Composite in Remotion 4 (`export_remotion_bundle.py` -> `video-editor/src/AGLShorts.tsx`)**
   - Do **not** hardcode `+0.14s` tail padding on every cut. Default tail padding is `0.00–0.04s`; use `-2 frames` (`-0.067s`) L/J-cut audio overlap on rapid back-and-forth exchanges, and `0.15s` (`4–5 frames`) deliberate pre-silence only before a twist or drop.
   - Keep all caption/UI elements inside the `x=540` centered axis (`maxWidth: 780px`, spanning `x=150..930`) and strictly above `y=1440` (`bottom >= 480`).
   - Render `subline` / context badge cleanly if defined in JSON; remove dead unused fields.
   - Use `@remotion/transitions` (`TransitionSeries`) or `3–5f` slide/wipe/zoom-punch cuts on beat boundaries (never pure-white flashbangs on light mode), plus dynamic BGM ducking (`-18 dB` idle -> `-26 dB` under speech, `0.15s` BGM mute before major drops).
   - Follow the **Light-Mode Editorial Broadcast System** (60-30-10 palette, custom monochrome `AGL` SVG wordmark, zero `//` or cheesy English labels, sharp `4px` tags, and `#14161D` YouTube bottom UI safe zone).

5. **Master Audio via `ffmpeg`**
   - Normalize final mix to **`-14.0 LUFS` (`±0.5 LU`)**, **`True Peak <= -1.0 dBTP`**, `LRA 4.0–6.5 LU` using `ffmpeg -af loudnorm`.

6. **Run Mandatory Quality Gate (Automated + Frame Inspection)**
   - Run the verification commands and `remotion still` visual inspection below before reporting completion.

## Hard Rules (Numerical Constraints)

| Parameter | Target / Constraint |
|---|---|
| Total Duration | `22.0s – 32.0s` (`660 – 960` frames @ 30fps) |
| Cut Duration | `1.5s – 3.5s` (hard max `4.0s` unless dramatic reaction + zoom motion) |
| Hook Window | First visual impact, SFX hit, and spoken hook start at `0.00s` (`f=0..45`) |
| Consecutive Freeze Cap | Max `2.2s` (`66f`); never freeze two consecutive cuts on the same frame |
| Resolution & FPS | `1080x1920` (9:16), `30fps` (or `60fps`) CFR `yuv420p` |
| Safe Zone (Top) | `y = 0..174` solid off-white (`#F5F6F8`) editorial brand header; custom monochrome `AGL` SVG wordmark (`height: 44–52px`) + 1px hairline + Japanese program title + `4px`-radius phase tag |
| Safe Zone (Bottom) | `y = 1445..1920` (24.5%) completely empty calm dark charcoal (`#14161D`) margin so YouTube Shorts white overlay UI stays 100% legible |
| Light-Mode Palette (60-30-10) | Base 60%: `#F5F6F8` canvas / `#FFFFFF` cards (`1px solid rgba(17,19,24,0.10)`); Text 30%: `#111318` deep charcoal / `#5A6270` muted slate; Accent 10%: strictly 2 accents — Crimson `#D92D3E` (werewolf/execution/danger) and Royal Cobalt `#1D5BFF` (seer/insight/emphasis) |
| Caption Horizontal Axis | Centered at `x = 540`, `maxWidth <= 780px` (`x = 150..930` clears both rails by `150px`); Mode B uses floating off-white cards (`rgba(245,246,248,0.96)`, `borderRadius: 8`, `boxShadow: 0 8px 24px rgba(17,19,24,0.14)`) |
| Caption Typography | `<= 10` JP chars/line, max `2` lines, BudouX bunsetsu breaks, unstroked `#111318` ink with `>= 1` keyword accent color (`#D92D3E` or `#1D5BFF`) |
| Audio Loudness | `-14.0 LUFS` (`-14.5` to `-13.5`), True Peak `<= -1.0 dBTP`, BGM ducked `-8 dB` under voice |

## Absolute Prohibitions ("AI Slop" Anti-Patterns)

Never ship any Shorts build containing these defects:

- **Upper Dead Void / Cropped Subject**: 3D framing leaving `> 25%` empty wall/ceiling void above the subject or slicing the bottom nameplate (`remotion_vega.png` defect: `camTarget.y = 1.2` pushed Vega below `y=1080`).
- **Ghost Studio HUD Bleed**: Leaving HTML `.phase-tag` (`DAY 1`) or `.turn-counter` (`27 / 32`) rendered under a semi-transparent top gradient (`y=0..206`).
- **Caption-on-Subject Collision**: Placing captions (`y=1170..1430`) over a full-bleed character's chest/chin (`remotion_subtext.png`), or showing green `ずんだもん` speaker pill over `Cygni`'s portrait without spatial separation.
- **Off-Center Optical Axis**: Shifting captions left (`left: 44, right: 148`, center `488px`) while header and avatar sit at `540px`.
- **Narration Redundancy ("代読み") & Outro Killers**: Commentator explaining facts already shown on screen, or ending with `"次回の公式戦もお楽しみに！"` / `"チャンネル登録よろしく"` instead of a seamless loop back to `0.0s`.
- **Procedural Sine-Wave Audio**: Python `math.sin()` BGM/SFX (`make_esports_bgm` / `make_sfx_wav`), flat BGM without ducking, or `-19 LUFS` quiet mixes.
- **Monotone Default TTS + Fixed Tail Gaps**: Using only VOICEVOX `"ノーマル"` with zero `intonationScale` tuning and hardcoded `+0.14s` post-cut silence.
- **Same-Clip Stagnation**: Playing 3 consecutive cuts (or `> 4s` frozen) on the exact same camera clip (`cut_05.mp4` repeated across `h03/h04/h05`).
- **AI Template Symbols & Cheesy English Stamps**: Any `//` delimiter (`AGL // ...`, `DAY 2 // 処刑`, `// Speaker`) or literal English stamps (`WINNER`, `MATCH END`). Use natural Japanese editorial copy (`人狼陣営の勝利`, `決着`, `2日目 処刑`) and separate elements with whitespace, font weight, or `1px` hairlines.
- **Neon / Purple-Pink Slop & Pill Spam**: Purple-to-pink gradients or purple neon frames on thought-reveal cards (use off-white card + `4px` crimson left vertical bar), colored neon `box-shadow`/`text-shadow`, heavy dark drop-shadows on light backgrounds, `borderRadius: 999` pill badges (use `4px` rectangular tags or borderless typography), 10+ rainbow speaker accent colors (restrict to charcoal/slate for commentators and faction crimson/cobalt for players), and pure-white screen flashbangs (`flashAlpha`).
- **White Bottom Safe Zone**: Leaving `y >= 1450` white/bright, which makes YouTube Shorts' white overlay UI unreadable. Always anchor `y >= 1445` in calm dark charcoal `#14161D`.
- **Motif-Cluttered Logo**: Adding wolves, shields, crowns, gradients, or glows to the `AGL` wordmark. Keep `video-editor/public/brand/agl-logo.svg` strictly monochrome geometric typography (`#111318` on light, `#F5F6F8` on dark).

## Quality Gate Checklist

Run these checks after every Remotion render before delivering the MP4:

### 1. Automated Stream & Loudness Audit
```powershell
ffprobe -v error -show_entries format=duration -show_entries stream=width,height,r_frame_rate -of json matches/agl_official_highlight_s3030_remotion.mp4
ffmpeg -nostats -i matches/agl_official_highlight_s3030_remotion.mp4 -af ebur128=peak=true -f null - 2>&1 | Select-String -Pattern "Integrated loudness|I:|LRA:|True peak|Peak:" -Context 0,2
```
Pass criteria:
- `width=1080`, `height=1920`, `22.0 <= duration <= 32.0`
- `Integrated loudness` between `-14.5` and `-13.5 LUFS`; `True peak <= -1.0 dBFS`

### 2. Automated Timeline Integrity Audit
Verify in `video-editor/src/timeline.json`:
- `totalFrames / fps` is between `22.0` and `32.0`.
- Every cut `durationInFrames` is `<= 120` (`4.0s`), except explicitly marked climax cuts with camera motion (`<= 135`).
- No two consecutive cuts share identical `clipSrc` and `freezeFrame: true`.
- Every JSON field emitted into `timeline.json` is actually rendered in `AGLShorts.tsx` (zero dead fields).

### 3. Visual Frame Inspection (Mandatory `read_file` on Stills)
Render 4 representative frames from `video-editor/` and inspect them directly with `read_file`:
```powershell
npx remotion still src/index.ts AGLShorts ../scratch/gate_hook.png --frame=15
npx remotion still src/index.ts AGLShorts ../scratch/gate_subtext.png --frame=<subtext_cut_start+15>
npx remotion still src/index.ts AGLShorts ../scratch/gate_climax.png --frame=<climax_cut_start+20>
npx remotion still src/index.ts AGLShorts ../scratch/gate_end.png --frame=<totalFrames-5>
```
Pass criteria on all 4 PNGs:
- [ ] Zero `//`, `WINNER`, or `MATCH END` strings anywhere on screen.
- [ ] Motif-free custom geometric `AGL` wordmark (`44–52px` tall) is crisply rendered in the top `#F5F6F8` brand header (`y = 0..174`) with zero ghost studio HUD bleeding through.
- [ ] Light-mode editorial palette (`#F5F6F8` / `#111318` / `#5A6270` + `#D92D3E` & `#1D5BFF`) is clean and broadcast-ready, with zero purple gradients, neon glows, or `borderRadius: 999` pills.
- [ ] Subject faces, eyes, and table vote tokens are 100% unobstructed by captions or cards.
- [ ] Top void above subject is `<= 20%` of the frame; bottom nameplate is never clipped.
- [ ] Caption block is visually centered on `x=540`, `<= 2` lines, with highlighted keyword color and calm dark charcoal (`#14161D`) bottom margin at `y >= 1445` for YouTube UI legibility.
