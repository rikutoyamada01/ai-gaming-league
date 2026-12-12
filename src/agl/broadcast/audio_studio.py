"""Studio-grade multi-layered DSP audio asset generator (48kHz stereo PCM WAV).

Produces broadcast-ready esports BGM and layered foley/impact SFX using numpy and scipy
filtering, noise transients, resonant modal synthesis, detuned supersaws, and stereo
Schroeder reverb — zero bare math.sin() buzzers.
"""

from __future__ import annotations

from pathlib import Path
import wave

import numpy as np
from scipy import signal

SAMPLE_RATE = 48000
DEFAULT_AUDIO_ROOT = Path(__file__).resolve().parents[3] / "video-editor" / "public" / "audio"


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray, peak_db: float = -1.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    stereo = np.stack([left, right], axis=-1).astype(np.float64)
    peak = float(np.max(np.abs(stereo)))
    if peak > 1e-9:
        target = 10.0 ** (peak_db / 20.0)
        stereo = stereo * (target / peak)
    stereo = np.clip(stereo, -0.999, 0.999)
    pcm = (stereo * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return path


def _schroeder_reverb(mono_or_stereo: np.ndarray, rt60: float = 1.1, wet: float = 0.28) -> tuple[np.ndarray, np.ndarray]:
    """Lightweight stereo Schroeder comb + allpass reverb tail."""
    if mono_or_stereo.ndim == 1:
        in_l = mono_or_stereo.copy()
        in_r = mono_or_stereo.copy()
    else:
        in_l = mono_or_stereo[:, 0].copy()
        in_r = mono_or_stereo[:, 1].copy()

    n = len(in_l)
    comb_delays_l = [1557, 1617, 1491, 1422]
    comb_delays_r = [1580, 1640, 1514, 1445]
    allpass_delays = [225, 556]

    def _run_channel(x: np.ndarray, delays: list[int]) -> np.ndarray:
        acc = np.zeros(n, dtype=np.float64)
        for d in delays:
            g = 10.0 ** (-3.0 * (d / SAMPLE_RATE) / max(0.15, rt60))
            b = np.zeros(d + 1, dtype=np.float64)
            b[d] = 1.0
            a = np.zeros(d + 1, dtype=np.float64)
            a[0] = 1.0
            a[d] = -g
            acc += signal.lfilter(b, a, x)
        y = acc / len(delays)
        for d in allpass_delays:
            g = 0.5
            b = np.zeros(d + 1, dtype=np.float64)
            b[0] = -g
            b[d] = 1.0
            a = np.zeros(d + 1, dtype=np.float64)
            a[0] = 1.0
            a[d] = -g
            y = signal.lfilter(b, a, y)
        # Gentle high-cut on reverb tail for warm dark studio space
        sos = signal.butter(2, 4800.0, btype="low", fs=SAMPLE_RATE, output="sos")
        y = signal.sosfilt(sos, y)
        return (1.0 - wet) * x + wet * y

    return _run_channel(in_l, comb_delays_l), _run_channel(in_r, comb_delays_r)


def _supersaw(t: np.ndarray, freq: float, detune_cents: list[float], rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Detuned stereo supersaw stack using band-limited additive/sawtooth blend."""
    left = np.zeros_like(t, dtype=np.float64)
    right = np.zeros_like(t, dtype=np.float64)
    for idx, cents in enumerate(detune_cents):
        f = freq * (2.0 ** (cents / 1200.0))
        phase = rng.uniform(0.0, 2.0 * np.pi)
        w = signal.sawtooth(2.0 * np.pi * f * t + phase)
        pan = 0.5 + 0.35 * ((-1.0) ** idx) * (abs(cents) / max(1.0, max(abs(c) for c in detune_cents)))
        left += w * (1.0 - pan)
        right += w * pan
    norm = max(1.0, len(detune_cents) * 0.55)
    return left / norm, right / norm


def _make_kick(n_samples: int) -> np.ndarray:
    t = np.arange(n_samples, dtype=np.float64) / SAMPLE_RATE
    # Pitch envelope from 165Hz -> 44Hz
    freq_env = 44.0 + 121.0 * np.exp(-t * 38.0)
    phase = 2.0 * np.pi * np.cumsum(freq_env) / SAMPLE_RATE
    body = np.sin(phase) * np.exp(-t * 11.5)
    # Punchy beater click transient (filtered noise burst)
    rng = np.random.default_rng(101)
    click_noise = rng.standard_normal(n_samples)
    sos_click = signal.butter(2, [1400.0, 4800.0], btype="band", fs=SAMPLE_RATE, output="sos")
    click = signal.sosfilt(sos_click, click_noise) * np.exp(-t * 240.0) * 0.45
    kick = np.tanh(1.8 * (body + click))
    # Clean sub highpass at 28Hz
    sos_hp = signal.butter(2, 28.0, btype="high", fs=SAMPLE_RATE, output="sos")
    return signal.sosfilt(sos_hp, kick)


def _make_snare(n_samples: int, seed: int = 202) -> tuple[np.ndarray, np.ndarray]:
    t = np.arange(n_samples, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    # Tonal shell snap (210Hz -> 145Hz)
    f_env = 145.0 + 75.0 * np.exp(-t * 45.0)
    phase = 2.0 * np.pi * np.cumsum(f_env) / SAMPLE_RATE
    shell = np.sin(phase) * np.exp(-t * 24.0) * 0.55
    # Crisp snare wires noise burst (bandpassed 1.2k - 9kHz)
    noise_l = rng.standard_normal(n_samples)
    noise_r = rng.standard_normal(n_samples)
    sos_wire = signal.butter(2, [1200.0, 9200.0], btype="band", fs=SAMPLE_RATE, output="sos")
    wire_l = signal.sosfilt(sos_wire, noise_l) * np.exp(-t * 17.0) * 0.65
    wire_r = signal.sosfilt(sos_wire, noise_r) * np.exp(-t * 17.0) * 0.65
    sn_l = np.tanh(1.5 * (shell + wire_l))
    sn_r = np.tanh(1.5 * (shell + wire_r))
    return sn_l, sn_r


def _make_hihat(n_samples: int, open_hat: bool = False, seed: int = 303) -> tuple[np.ndarray, np.ndarray]:
    t = np.arange(n_samples, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    # Metallic square-wave cluster + high-passed white noise
    metal = np.zeros(n_samples, dtype=np.float64)
    for f in (3250.0, 4180.0, 5620.0, 7410.0, 9130.0):
        metal += signal.square(2.0 * np.pi * f * t + rng.uniform(0, 6.28)) * 0.14
    noise_l = rng.standard_normal(n_samples) + metal
    noise_r = rng.standard_normal(n_samples) + metal
    sos_hp = signal.butter(3, 6800.0, btype="high", fs=SAMPLE_RATE, output="sos")
    decay = 14.0 if open_hat else 62.0
    env = np.exp(-t * decay)
    return signal.sosfilt(sos_hp, noise_l) * env * 0.35, signal.sosfilt(sos_hp, noise_r) * env * 0.35


def generate_bgm_tense(out_path: Path, duration_sec: float = 40.0, bpm: float = 128.0) -> Path:
    """Dark esports tense 128 BPM underscore with punchy drums, resonant saw bass & minor pad."""
    rng = np.random.default_rng(42)
    beat_sec = 60.0 / bpm
    bar_sec = beat_sec * 4.0
    num_bars = int(np.ceil(duration_sec / bar_sec))
    total_sec = num_bars * bar_sec
    n = int(round(total_sec * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    mix_l = np.zeros(n, dtype=np.float64)
    mix_r = np.zeros(n, dtype=np.float64)

    # 1. Punchy Drum Groove (Kick + Snare/Clap + 16th Hi-Hat with swing)
    kick_len = int(0.32 * SAMPLE_RATE)
    kick_wav = _make_kick(kick_len)
    snare_len = int(0.28 * SAMPLE_RATE)
    hat_len = int(0.09 * SAMPLE_RATE)
    open_hat_len = int(0.22 * SAMPLE_RATE)

    step16 = beat_sec / 4.0
    total_steps = num_bars * 16
    kick_pattern = {0, 3, 6, 8, 10, 14}  # Driving modern esports break/four-on-floor hybrid
    snare_pattern = {4, 12}

    # Sidechain ducking envelope generated from kicks for pumping clarity
    sidechain = np.ones(n, dtype=np.float64)

    for step in range(total_steps):
        s_in_bar = step % 16
        swing = 0.012 if (s_in_bar % 2 == 1) else 0.0
        pos = int(round((step * step16 + swing) * SAMPLE_RATE))
        if pos >= n:
            break

        if s_in_bar in kick_pattern:
            end = min(n, pos + kick_len)
            gain = 0.92 if s_in_bar in (0, 8) else 0.72
            mix_l[pos:end] += kick_wav[: end - pos] * gain
            mix_r[pos:end] += kick_wav[: end - pos] * gain
            # Carve sidechain dip on pad/bass
            sc_len = min(n - pos, int(0.16 * SAMPLE_RATE))
            sc_t = np.arange(sc_len, dtype=np.float64) / SAMPLE_RATE
            dip = 1.0 - 0.55 * np.exp(-sc_t * 22.0)
            sidechain[pos : pos + sc_len] = np.minimum(sidechain[pos : pos + sc_len], dip)

        if s_in_bar in snare_pattern:
            sl, sr = _make_snare(snare_len, seed=200 + step)
            end = min(n, pos + snare_len)
            mix_l[pos:end] += sl[: end - pos] * 0.52
            mix_r[pos:end] += sr[: end - pos] * 0.52

        # Crisp 16th hi-hats with accents
        is_open = s_in_bar in (2, 10)
        hl_len = open_hat_len if is_open else hat_len
        hl, hr = _make_hihat(hl_len, open_hat=is_open, seed=500 + step)
        vel = 0.28 if is_open else (0.24 if s_in_bar % 2 == 0 else 0.13)
        end = min(n, pos + hl_len)
        mix_l[pos:end] += hl[: end - pos] * vel
        mix_r[pos:end] += hr[: end - pos] * vel

    # 2. Resonant Low-Pass Sawtooth Sub-Bass Riff (D minor Phrygian dark progression: Dm -> Bb -> C -> A)
    # Frequencies: D2=73.42, F2=87.31, Bb1=58.27, C2=65.41, A1=55.00
    bass_bars = [
        [73.42, 73.42, 73.42, 87.31, 73.42, 73.42, 65.41, 73.42],
        [58.27, 58.27, 58.27, 65.41, 58.27, 58.27, 73.42, 58.27],
        [65.41, 65.41, 65.41, 73.42, 65.41, 65.41, 87.31, 65.41],
        [55.00, 55.00, 58.27, 55.00, 65.41, 55.00, 73.42, 55.00],
    ]
    bass_l = np.zeros(n, dtype=np.float64)
    bass_r = np.zeros(n, dtype=np.float64)
    step8 = beat_sec / 2.0
    for bar_idx in range(num_bars):
        notes = bass_bars[bar_idx % len(bass_bars)]
        for i8, freq in enumerate(notes):
            p0 = int(round((bar_idx * bar_sec + i8 * step8) * SAMPLE_RATE))
            p1 = min(n, int(round((bar_idx * bar_sec + (i8 + 1) * step8) * SAMPLE_RATE)))
            seg_n = p1 - p0
            if seg_n <= 0:
                continue
            lt = np.arange(seg_n, dtype=np.float64) / SAMPLE_RATE
            sl, sr = _supersaw(lt, freq, [-7.0, 0.0, 7.0], rng)
            # Add tight sub octave fundamental underneath saw
            sub = np.sin(2.0 * np.pi * freq * lt) * 0.55
            env = (1.0 - np.exp(-lt * 180.0)) * np.exp(-lt * 4.2)
            # Filter saw through resonant low-pass (gives gritty cyberpunk pluck)
            sos_lp = signal.butter(3, 520.0, btype="low", fs=SAMPLE_RATE, output="sos")
            fl = signal.sosfilt(sos_lp, sl) * 0.65 + sub
            fr = signal.sosfilt(sos_lp, sr) * 0.65 + sub
            bass_l[p0:p1] += fl * env
            bass_r[p0:p1] += fr * env

    # Subtle bass saturation
    bass_l = np.tanh(bass_l * 1.4) * 0.44 * sidechain
    bass_r = np.tanh(bass_r * 1.4) * 0.44 * sidechain

    # 3. Detuned Minor Dark Synth Pad with Stereo Schroeder Reverb Tail
    chords = [
        [146.83, 220.00, 261.63, 349.23],  # Dm7
        [116.54, 174.61, 220.00, 293.66],  # Bbmaj7
        [130.81, 196.00, 261.63, 329.63],  # Csus/add
        [110.00, 164.81, 220.00, 277.18],  # A7 tension
    ]
    pad_l = np.zeros(n, dtype=np.float64)
    pad_r = np.zeros(n, dtype=np.float64)
    for bar_idx in range(num_bars):
        chord = chords[bar_idx % len(chords)]
        p0 = int(round(bar_idx * bar_sec * SAMPLE_RATE))
        p1 = min(n, int(round((bar_idx + 1) * bar_sec * SAMPLE_RATE)))
        seg_n = p1 - p0
        if seg_n <= 0:
            continue
        lt = np.arange(seg_n, dtype=np.float64) / SAMPLE_RATE
        env = np.minimum(1.0, lt / 0.25) * np.minimum(1.0, (seg_n / SAMPLE_RATE - lt) / 0.18)
        for f in chord:
            pl, pr = _supersaw(lt, f, [-14.0, -5.0, 5.0, 14.0], rng)
            pad_l[p0:p1] += pl * env * 0.12
            pad_r[p0:p1] += pr * env * 0.12

    # Warm dark low-pass filter on pad + stereo reverb
    sos_pad = signal.butter(3, 1350.0, btype="low", fs=SAMPLE_RATE, output="sos")
    pad_l = signal.sosfilt(sos_pad, pad_l)
    pad_r = signal.sosfilt(sos_pad, pad_r)
    pad_l, pad_r = _schroeder_reverb(np.stack([pad_l, pad_r], axis=-1), rt60=1.6, wet=0.45)

    # 4. Tense 16th-note Pluck Arp (subtle upper-mid rhythmic energy)
    arp_notes = [587.33, 659.25, 698.46, 880.00, 698.46, 659.25, 587.33, 523.25]
    arp_l = np.zeros(n, dtype=np.float64)
    arp_r = np.zeros(n, dtype=np.float64)
    for step in range(total_steps):
        if step % 2 != 0:
            continue
        p0 = int(round(step * step16 * SAMPLE_RATE))
        seg_n = min(n - p0, int(0.14 * SAMPLE_RATE))
        if seg_n <= 0:
            continue
        lt = np.arange(seg_n, dtype=np.float64) / SAMPLE_RATE
        f = arp_notes[(step // 2) % len(arp_notes)]
        # FM metallic pluck
        mod = np.sin(2.0 * np.pi * f * 2.0 * lt) * 1.4 * np.exp(-lt * 22.0)
        tone = np.sin(2.0 * np.pi * f * lt + mod) * np.exp(-lt * 18.0) * 0.08
        pan = 0.25 if ((step // 2) % 2 == 0) else 0.75
        arp_l[p0 : p0 + seg_n] += tone * (1.0 - pan)
        arp_r[p0 : p0 + seg_n] += tone * pan
    arp_l, arp_r = _schroeder_reverb(np.stack([arp_l, arp_r], axis=-1), rt60=0.9, wet=0.35)

    # Combine stems with headroom & soft-clip mastering polish
    total_l = mix_l * 0.72 + bass_l + pad_l * 0.42 * sidechain + arp_l * 0.55
    total_r = mix_r * 0.72 + bass_r + pad_r * 0.42 * sidechain + arp_r * 0.55

    # Gentle master bus compression/saturation + DC highpass
    sos_dc = signal.butter(2, 30.0, btype="high", fs=SAMPLE_RATE, output="sos")
    total_l = np.tanh(signal.sosfilt(sos_dc, total_l) * 1.15)
    total_r = np.tanh(signal.sosfilt(sos_dc, total_r) * 1.15)
    return _write_stereo_wav(out_path, total_l, total_r, peak_db=-1.5)


def generate_sfx_whoosh(out_path: Path) -> Path:
    """Layered stereo filtered noise-sweep whoosh (0.26s)."""
    dur = 0.26
    n = int(SAMPLE_RATE * dur)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.default_rng(701)
    noise_l = rng.standard_normal(n)
    noise_r = rng.standard_normal(n)

    # Multi-band time-varying crossfade sweep (low -> mid -> high -> air)
    b1 = signal.butter(2, [200.0, 900.0], btype="band", fs=SAMPLE_RATE, output="sos")
    b2 = signal.butter(2, [900.0, 2800.0], btype="band", fs=SAMPLE_RATE, output="sos")
    b3 = signal.butter(2, [2800.0, 8200.0], btype="band", fs=SAMPLE_RATE, output="sos")

    env_low = np.exp(-((t - 0.06) / 0.055) ** 2)
    env_mid = np.exp(-((t - 0.12) / 0.055) ** 2)
    env_hi = np.exp(-((t - 0.16) / 0.055) ** 2)

    # Left-to-right stereo pan motion
    pan_l = np.cos((t / dur) * np.pi * 0.5)
    pan_r = np.sin((t / dur) * np.pi * 0.5)

    wl = (
        signal.sosfilt(b1, noise_l) * env_low * 0.85
        + signal.sosfilt(b2, noise_l) * env_mid * 1.05
        + signal.sosfilt(b3, noise_l) * env_hi * 0.72
    ) * (0.55 + 0.45 * pan_l)
    wr = (
        signal.sosfilt(b1, noise_r) * env_low * 0.85
        + signal.sosfilt(b2, noise_r) * env_mid * 1.05
        + signal.sosfilt(b3, noise_r) * env_hi * 0.72
    ) * (0.55 + 0.45 * pan_r)

    fade = np.minimum(1.0, t / 0.015) * np.minimum(1.0, (dur - t) / 0.04)
    return _write_stereo_wav(out_path, wl * fade, wr * fade, peak_db=-2.0)


def generate_sfx_gavel_boom(out_path: Path) -> Path:
    """Heavy cinematic sub-drop + punchy transient wood/metal slam + hall tail (0.68s)."""
    dur = 0.68
    n = int(SAMPLE_RATE * dur)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.default_rng(702)

    # Sub-drop 125Hz -> 33Hz
    f_sub = 33.0 + 92.0 * np.exp(-t * 14.0)
    phase = 2.0 * np.pi * np.cumsum(f_sub) / SAMPLE_RATE
    sub = np.tanh(2.1 * np.sin(phase)) * np.exp(-t * 5.2) * 0.95

    # Sharp transient crack (woody gavel body + high snap noise)
    noise_l = rng.standard_normal(n)
    noise_r = rng.standard_normal(n)
    sos_wood = signal.butter(3, [320.0, 1650.0], btype="band", fs=SAMPLE_RATE, output="sos")
    sos_crack = signal.butter(2, [2400.0, 9500.0], btype="band", fs=SAMPLE_RATE, output="sos")

    wood_l = signal.sosfilt(sos_wood, noise_l) * np.exp(-t * 36.0) * 1.35
    wood_r = signal.sosfilt(sos_wood, noise_r) * np.exp(-t * 36.0) * 1.35
    crack_l = signal.sosfilt(sos_crack, noise_l) * np.exp(-t * 70.0) * 0.9
    crack_r = signal.sosfilt(sos_crack, noise_r) * np.exp(-t * 70.0) * 0.9

    raw_l = np.tanh(1.5 * (sub + wood_l + crack_l))
    raw_r = np.tanh(1.5 * (sub + wood_r + crack_r))
    rev_l, rev_r = _schroeder_reverb(np.stack([raw_l, raw_r], axis=-1), rt60=0.85, wet=0.28)
    fade = np.minimum(1.0, (dur - t) / 0.08)
    return _write_stereo_wav(out_path, rev_l * fade, rev_r * fade, peak_db=-1.2)


def generate_sfx_token_clack(out_path: Path) -> Path:
    """Crisp woody/ceramic resonant tabletop vote token clack with micro double-bounce (0.28s)."""
    dur = 0.28
    n = int(SAMPLE_RATE * dur)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.default_rng(703)

    def _clack_hit(delay_sec: float, gain: float) -> tuple[np.ndarray, np.ndarray]:
        dt = np.maximum(0.0, t - delay_sec)
        mask = (t >= delay_sec).astype(np.float64)
        # Inharmonic modal resonances of thick poker/wood chip
        modes = [(620.0, 48.0, 0.55), (1485.0, 62.0, 0.45), (2740.0, 80.0, 0.35), (4320.0, 105.0, 0.22)]
        body = np.zeros(n, dtype=np.float64)
        for f, dec, amp in modes:
            body += amp * np.sin(2.0 * np.pi * f * dt) * np.exp(-dt * dec)
        # Transient click excitation
        imp_l = rng.standard_normal(n) * np.exp(-dt * 260.0)
        imp_r = rng.standard_normal(n) * np.exp(-dt * 260.0)
        sos = signal.butter(2, [1100.0, 7500.0], btype="band", fs=SAMPLE_RATE, output="sos")
        cl = (body + signal.sosfilt(sos, imp_l) * 0.75) * mask * gain
        cr = (body + signal.sosfilt(sos, imp_r) * 0.75) * mask * gain
        return cl, cr

    l1, r1 = _clack_hit(0.000, 1.0)
    l2, r2 = _clack_hit(0.068, 0.42)
    l3, r3 = _clack_hit(0.112, 0.18)
    rev_l, rev_r = _schroeder_reverb(np.stack([l1 + l2 + l3, r1 + r2 + r3], axis=-1), rt60=0.35, wet=0.18)
    return _write_stereo_wav(out_path, rev_l, rev_r, peak_db=-1.8)


def generate_sfx_shield_save(out_path: Path) -> Path:
    """Shimmering FM crystal bell chord + warm protective energy pulse for Knight GJ save (0.78s)."""
    dur = 0.78
    n = int(SAMPLE_RATE * dur)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.default_rng(704)

    # Heroic Dmaj9 shimmer arpeggiated within 90ms
    notes = [(587.33, 0.00), (880.00, 0.03), (1108.73, 0.06), (1318.51, 0.09), (1760.00, 0.12)]
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    for idx, (freq, start) in enumerate(notes):
        dt = np.maximum(0.0, t - start)
        mask = (t >= start).astype(np.float64)
        # FM crystalline bell ratio 1 : 2.756
        mod_idx = 3.2 * np.exp(-dt * 11.0)
        mod = np.sin(2.0 * np.pi * (freq * 2.756) * dt) * mod_idx
        carrier = np.sin(2.0 * np.pi * freq * dt + mod) * np.exp(-dt * 4.5) * mask
        # Subtle detuned chorus twin
        carrier2 = np.sin(2.0 * np.pi * (freq * 1.004) * dt + mod * 0.8) * np.exp(-dt * 4.5) * mask
        pan = 0.25 + 0.5 * (idx / max(1, len(notes) - 1))
        left += (carrier * (1.0 - pan) + carrier2 * pan) * 0.28
        right += (carrier * pan + carrier2 * (1.0 - pan)) * 0.28

    # Warm energy dome whoosh underneath
    noise = rng.standard_normal(n)
    sos_shimmer = signal.butter(2, [3500.0, 11000.0], btype="band", fs=SAMPLE_RATE, output="sos")
    sparkle = signal.sosfilt(sos_shimmer, noise) * np.exp(-((t - 0.14) / 0.10) ** 2) * 0.16
    sub_glow = np.sin(2.0 * np.pi * 146.83 * t) * np.exp(-t * 5.0) * 0.28

    rev_l, rev_r = _schroeder_reverb(
        np.stack([left + sparkle + sub_glow, right + sparkle + sub_glow], axis=-1), rt60=1.25, wet=0.42
    )
    fade = np.minimum(1.0, (dur - t) / 0.10)
    return _write_stereo_wav(out_path, rev_l * fade, rev_r * fade, peak_db=-1.5)


def generate_sfx_twist_riser(out_path: Path) -> Path:
    """Tense heartbeat + rising resonant filtered noise/saw sweep into sharp micro-hit (0.58s)."""
    dur = 0.58
    n = int(SAMPLE_RATE * dur)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.default_rng(705)

    rise_end = 0.44
    norm_r = np.clip(t / rise_end, 0.0, 1.0)
    rise_mask = (t < rise_end).astype(np.float64)

    # Rising pitch-bent detuned sawtooth tension
    f_sweep = 140.0 * (2.0 ** (norm_r * 2.6))
    ph1 = 2.0 * np.pi * np.cumsum(f_sweep) / SAMPLE_RATE
    ph2 = 2.0 * np.pi * np.cumsum(f_sweep * 1.012) / SAMPLE_RATE
    saw_l = signal.sawtooth(ph1) * (norm_r ** 1.6) * rise_mask * 0.35
    saw_r = signal.sawtooth(ph2) * (norm_r ** 1.6) * rise_mask * 0.35

    # Filtered noise breath swelling upward
    nl = rng.standard_normal(n)
    nr = rng.standard_normal(n)
    sos_hi = signal.butter(2, [900.0, 6200.0], btype="band", fs=SAMPLE_RATE, output="sos")
    air_l = signal.sosfilt(sos_hi, nl) * (norm_r ** 2.2) * rise_mask * 0.45
    air_r = signal.sosfilt(sos_hi, nr) * (norm_r ** 2.2) * rise_mask * 0.45

    # Double tense heartbeat thumps at t=0.05s and t=0.23s
    hb = np.zeros(n, dtype=np.float64)
    for beat_t, amp in ((0.04, 0.65), (0.22, 0.85)):
        dt = np.maximum(0.0, t - beat_t)
        m = (t >= beat_t).astype(np.float64)
        f_hb = 42.0 + 55.0 * np.exp(-dt * 28.0)
        hb += np.sin(2.0 * np.pi * np.cumsum(f_hb) / SAMPLE_RATE) * np.exp(-dt * 18.0) * m * amp

    # Sharp climax impact at t=0.44s
    dt_hit = np.maximum(0.0, t - rise_end)
    hit_mask = (t >= rise_end).astype(np.float64)
    f_hit = 38.0 + 110.0 * np.exp(-dt_hit * 25.0)
    hit_sub = np.tanh(2.2 * np.sin(2.0 * np.pi * np.cumsum(f_hit) / SAMPLE_RATE)) * np.exp(-dt_hit * 14.0) * hit_mask
    sos_snap = signal.butter(2, [1800.0, 8800.0], btype="band", fs=SAMPLE_RATE, output="sos")
    snap_l = signal.sosfilt(sos_snap, nl) * np.exp(-dt_hit * 50.0) * hit_mask * 0.75
    snap_r = signal.sosfilt(sos_snap, nr) * np.exp(-dt_hit * 50.0) * hit_mask * 0.75

    out_l = np.tanh(1.35 * (saw_l + air_l + hb * 0.55 + hit_sub * 0.85 + snap_l))
    out_r = np.tanh(1.35 * (saw_r + air_r + hb * 0.55 + hit_sub * 0.85 + snap_r))
    fade = np.minimum(1.0, (dur - t) / 0.05)
    return _write_stereo_wav(out_path, out_l * fade, out_r * fade, peak_db=-1.3)


def generate_sfx_glitch_tick(out_path: Path) -> Path:
    """Crisp cybernetic UI micro-glitch & high-tech telemetry click for thought_reveal (0.24s)."""
    dur = 0.24
    n = int(SAMPLE_RATE * dur)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.default_rng(706)

    # Bit-crushed telemetry bursts
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    bursts = [(0.00, 0.032, 1760.0, 0.8), (0.045, 0.025, 2637.0, 0.65), (0.088, 0.055, 1318.5, 0.5)]
    for start, blen, freq, gain in bursts:
        mask = ((t >= start) & (t < start + blen)).astype(np.float64)
        dt = np.maximum(0.0, t - start)
        raw = signal.square(2.0 * np.pi * freq * dt) * 0.35 + rng.standard_normal(n) * 0.45
        # Quantize subtly for digital texture
        crushed = np.round(raw * 6.0) / 6.0
        env = np.exp(-dt * 42.0) * mask * gain
        left += crushed * env
        right += np.roll(crushed, 18) * env

    sos_bp = signal.butter(2, [900.0, 8400.0], btype="band", fs=SAMPLE_RATE, output="sos")
    out_l = signal.sosfilt(sos_bp, left)
    out_r = signal.sosfilt(sos_bp, right)
    # Add tight tactile sub-click at t=0
    sub_click = np.sin(2.0 * np.pi * 190.0 * t) * np.exp(-t * 95.0) * 0.5
    return _write_stereo_wav(out_path, out_l + sub_click, out_r + sub_click, peak_db=-2.0)


def generate_sfx_victory_sting(out_path: Path) -> Path:
    """Dramatic esports brassy supersaw victory/climax chord sting + sub drop (0.85s)."""
    dur = 0.85
    n = int(SAMPLE_RATE * dur)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.default_rng(707)

    # Bold power chord D3 + A3 + D4 + F#4 + A4
    chord = [146.83, 220.00, 293.66, 369.99, 440.00]
    bl = np.zeros(n, dtype=np.float64)
    br = np.zeros(n, dtype=np.float64)
    for f in chord:
        sl, sr = _supersaw(t, f, [-12.0, -4.0, 4.0, 12.0], rng)
        bl += sl * 0.24
        br += sr * 0.24

    env = (1.0 - np.exp(-t * 65.0)) * np.exp(-t * 2.6)
    sos_brass = signal.butter(3, 2800.0, btype="low", fs=SAMPLE_RATE, output="sos")
    bl = signal.sosfilt(sos_brass, bl) * env
    br = signal.sosfilt(sos_brass, br) * env

    # Sub impact foundation
    f_sub = 36.7 + 75.0 * np.exp(-t * 18.0)
    sub = np.tanh(1.8 * np.sin(2.0 * np.pi * np.cumsum(f_sub) / SAMPLE_RATE)) * np.exp(-t * 5.0) * 0.65

    rev_l, rev_r = _schroeder_reverb(np.stack([bl + sub, br + sub], axis=-1), rt60=1.35, wet=0.38)
    fade = np.minimum(1.0, (dur - t) / 0.12)
    return _write_stereo_wav(out_path, rev_l * fade, rev_r * fade, peak_db=-1.2)


def ensure_studio_audio_assets(audio_root: Path = DEFAULT_AUDIO_ROOT, force: bool = False) -> dict[str, Path]:
    """Generate/verify all studio-grade BGM and SFX WAV assets."""
    bgm_dir = audio_root / "bgm"
    sfx_dir = audio_root / "sfx"
    bgm_dir.mkdir(parents=True, exist_ok=True)
    sfx_dir.mkdir(parents=True, exist_ok=True)

    targets: dict[str, tuple[Path, callable]] = {
        "bgm_tense": (bgm_dir / "bgm_tense.wav", lambda p: generate_bgm_tense(p, duration_sec=40.0, bpm=128.0)),
        "whoosh": (sfx_dir / "whoosh.wav", generate_sfx_whoosh),
        "gavel_boom": (sfx_dir / "gavel_boom.wav", generate_sfx_gavel_boom),
        "token_clack": (sfx_dir / "token_clack.wav", generate_sfx_token_clack),
        "shield_save": (sfx_dir / "shield_save.wav", generate_sfx_shield_save),
        "twist_riser": (sfx_dir / "twist_riser.wav", generate_sfx_twist_riser),
        "glitch_tick": (sfx_dir / "glitch_tick.wav", generate_sfx_glitch_tick),
        "victory_sting": (sfx_dir / "victory_sting.wav", generate_sfx_victory_sting),
    }

    resolved: dict[str, Path] = {}
    for key, (path, builder) in targets.items():
        if force or not path.exists() or path.stat().st_size < 4096:
            builder(path)
            print(f"[AudioStudio] Generated {key} -> {path.name} ({path.stat().st_size // 1024} KB)")
        resolved[key] = path
    return resolved


if __name__ == "__main__":
    ensure_studio_audio_assets(force=True)
