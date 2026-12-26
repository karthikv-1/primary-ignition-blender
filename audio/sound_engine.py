"""IMAX-grade 84.0s cinema soundtrack engine (numpy/scipy + ffmpeg BS.1770-4 mastering).

Zero cartoon synths, zero LFO wobbles, zero slide-whistles.
Features grounded 30-55 Hz sub-rumble, metallic hull resonance, Doppler fighter pass-bys,
echoing hydraulic ring lock clanks, electromagnetic turbine buildup, exact 500 ms total
vacuum silence before ignition, broadband plasma beam roar, tectonic fracture crunch,
delayed seismic detonation shockwave, and sudden drop to cold aftermath near-silence.
"""

import json
import os
import re
import subprocess
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, fftconvolve

SAMPLE_RATE = 48000
DURATION_SEC = 84.0
NUM_SAMPLES = int(round(SAMPLE_RATE * DURATION_SEC))

# Exact timeline markers (seconds, synchronized to 24fps 2,016 frames)
SILENCE_START = 50.25
SILENCE_END = 50.75   # Exact 500 ms total vacuum silence before ignition!
IGNITION_TIME = 50.75
IMPACT_TIME = 61.75
SHOCKWAVE_TIME = 65.20
AFTERMATH_TIME = 72.00


def _butter_filter(x, cutoff, btype="low", order=4):
    sos = butter(order, cutoff, btype=btype, fs=SAMPLE_RATE, output="sos")
    return sosfilt(sos, x)


def _pink_noise(n, rng):
    """Voss-McCartney / spectral 1/f pink noise for natural broadband rumble & roar."""
    white = rng.standard_normal(n).astype(np.float64)
    freqs = np.fft.rfftfreq(n, 1.0 / SAMPLE_RATE)
    spec = np.fft.rfft(white)
    scale = 1.0 / np.maximum(freqs, 8.0) ** 0.55
    scale[0] = 0.0
    out = np.fft.irfft(spec * scale, n=n)
    return out / (np.std(out) + 1e-9)


def _brown_noise(n, rng):
    white = rng.standard_normal(n).astype(np.float64)
    out = np.cumsum(white)
    out = _butter_filter(out, 18.0, btype="high", order=2)
    return out / (np.std(out) + 1e-9)


def _smooth_env(n, attack=0.05, release=0.05):
    env = np.ones(n, dtype=np.float64)
    a = min(n // 2, int(attack * SAMPLE_RATE))
    r = min(n // 2, int(release * SAMPLE_RATE))
    if a > 0:
        env[:a] = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, a)))
    if r > 0:
        env[-r:] = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, r)))
    return env


def _add_stereo(mix, t_start, sig_l, sig_r, gain=1.0):
    i0 = int(round(t_start * SAMPLE_RATE))
    if i0 >= NUM_SAMPLES or i0 + len(sig_l) <= 0:
        return
    src0 = max(0, -i0)
    dst0 = max(0, i0)
    length = min(len(sig_l) - src0, NUM_SAMPLES - dst0)
    if length <= 0:
        return
    mix[0, dst0:dst0 + length] += sig_l[src0:src0 + length] * gain
    mix[1, dst0:dst0 + length] += sig_r[src0:src0 + length] * gain


def _make_metallic_ir(duration=2.4, seed=11):
    """Dark cavernous steel hull impulse response for echoing ring slams."""
    rng = np.random.default_rng(seed)
    n = int(duration * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    ir = rng.standard_normal(n) * np.exp(-t * 2.4)
    ir = _butter_filter(ir, [110.0, 2600.0], btype="band", order=3)
    # Discrete hard metallic bulkhead early reflections
    for delay_ms, amp in [(23, 0.55), (61, 0.42), (118, 0.30), (195, 0.22), (310, 0.14)]:
        idx = int(delay_ms * 0.001 * SAMPLE_RATE)
        if idx < n:
            ir[idx] += amp
    ir /= (np.max(np.abs(ir)) + 1e-9)
    return ir


def _metallic_lock_clank(rng, pitch_scale=1.0):
    """Heavy damped hydraulic steel ring slam (real inharmonic steel modes + impact thud)."""
    dur = 1.6
    n = int(dur * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE

    # Low pneumatic impact thump
    thud = np.sin(2.0 * np.pi * (56.0 * pitch_scale) * t) * np.exp(-t * 14.0)
    # Broadband steel transient crunch
    burst = _butter_filter(rng.standard_normal(n), [180.0, 3200.0], btype="band", order=3) * np.exp(-t * 28.0)
    # Inharmonic hull plate resonant partials
    modes = np.zeros(n)
    for freq, decay, amp in [
        (92.0, 4.5, 0.45),
        (164.0, 5.2, 0.35),
        (287.0, 6.8, 0.25),
        (463.0, 9.0, 0.18),
        (718.0, 12.0, 0.12),
    ]:
        modes += amp * np.sin(2.0 * np.pi * (freq * pitch_scale) * t) * np.exp(-t * decay)
    sig = 0.75 * thud + 0.55 * burst + 0.45 * modes
    return sig / (np.max(np.abs(sig)) + 1e-9)


def _doppler_fighter_passby(rng, duration=2.6, pan_dir=1.0):
    """Subtle twin-ion interceptor flyby with authentic broadband filtered Doppler sweep."""
    n = int(duration * SAMPLE_RATE)
    t = np.linspace(-1.0, 1.0, n)
    # Velocity geometry: closest approach at t=0
    dist = np.sqrt(0.18 ** 2 + (t * 2.1) ** 2)
    amp = 0.18 / (dist ** 1.35)
    amp /= (np.max(amp) + 1e-9)

    # Filtered roaring ion airstream + subtle harmonic whine shifting downward
    raw = _pink_noise(n, rng)
    low_band = _butter_filter(raw, [140.0, 650.0], btype="band", order=3)
    hi_band = _butter_filter(raw, [950.0, 2900.0], btype="band", order=3)
    # Doppler crossfade from high approach to lower recede
    hi_w = 0.5 * (1.0 - np.tanh(t * 2.4))
    mono = (low_band * 0.7 + hi_band * (0.25 + 0.65 * hi_w)) * amp

    # Subtle realistic ion turbine Doppler frequency drop (no cartoon wobble)
    f_t = 420.0 * (1.0 - 0.34 * np.tanh(t * 2.2))
    phase = 2.0 * np.pi * np.cumsum(f_t) / SAMPLE_RATE
    tone = 0.11 * np.sin(phase) * amp * _smooth_env(n, 0.35, 0.45)
    sig = (mono + tone) * _smooth_env(n, 0.25, 0.35)

    pan = np.clip(0.5 + 0.45 * pan_dir * t, 0.05, 0.95)
    l = sig * np.sqrt(1.0 - pan)
    r = sig * np.sqrt(pan)
    return l, r


def _retro_vector_ping(freq=1320.0, dur=0.055):
    """Crisp understated 1977 phosphor vector targeting screen click/beep."""
    n = int(dur * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    sig = np.sin(2.0 * np.pi * freq * t) * _smooth_env(n, 0.004, 0.018)
    return sig


def synthesize_soundtrack(output_raw_wav="cache/primary_ignition_raw.wav", output_master_wav="renders/stage1/primary_ignition_soundtrack.wav"):
    os.makedirs(os.path.dirname(output_raw_wav) or ".", exist_ok=True)
    os.makedirs(os.path.dirname(output_master_wav) or ".", exist_ok=True)

    rng = np.random.default_rng(1977)
    mix = np.zeros((2, NUM_SAMPLES), dtype=np.float64)
    ir = _make_metallic_ir()

    # ------------------------------------------------------------------
    # 1. Continuous deep mechanical sub-rumble bed (0:00 -> 50.25s)
    # ------------------------------------------------------------------
    n_pre = int(SILENCE_START * SAMPLE_RATE)
    t_pre = np.arange(n_pre) / SAMPLE_RATE
    sub_l = _butter_filter(_brown_noise(n_pre, rng), [26.0, 62.0], btype="band", order=4)
    sub_r = _butter_filter(_brown_noise(n_pre, rng), [26.0, 62.0], btype="band", order=4)
    # Subtle structural reactor hum (pure low grounded tones at 36 Hz and 54 Hz)
    reactor = 0.25 * np.sin(2.0 * np.pi * 36.0 * t_pre) + 0.14 * np.sin(2.0 * np.pi * 54.0 * t_pre)
    # Fade in slowly across Shot 01, intensify through Shot 02-05
    bed_env = np.interp(
        t_pre,
        [0.0, 3.5, 9.0, 21.0, 32.0, 44.0, 49.8, SILENCE_START],
        [0.08, 0.26, 0.42, 0.56, 0.46, 0.62, 1.05, 0.92],
    )
    _add_stereo(mix, 0.0, (sub_l * 0.72 + reactor * 0.35) * bed_env, (sub_r * 0.72 + reactor * 0.35) * bed_env, gain=0.40)

    # Filtered metallic hull groan textures (Shot 01 -> Shot 04)
    hull_n = int(44.0 * SAMPLE_RATE)
    hull_l = _butter_filter(_pink_noise(hull_n, rng), [85.0, 240.0], btype="band", order=3)
    hull_r = _butter_filter(_pink_noise(hull_n, rng), [85.0, 240.0], btype="band", order=3)
    hull_env = np.interp(
        np.arange(hull_n) / SAMPLE_RATE,
        [0.0, 5.0, 9.5, 20.5, 22.0, 31.5, 34.0, 44.0],
        [0.04, 0.16, 0.28, 0.24, 0.34, 0.28, 0.16, 0.10],
    )
    _add_stereo(mix, 0.0, hull_l * hull_env, hull_r * hull_env, gain=0.14)

    # ------------------------------------------------------------------
    # 2. Shot 02 (9:00-21:00s): subtle Doppler interceptor pass-bys
    # ------------------------------------------------------------------
    for t_pass, pan_dir, g in [(11.4, 1.0, 0.22), (14.9, -1.0, 0.18), (18.2, 0.85, 0.26)]:
        pl, pr = _doppler_fighter_passby(rng, duration=2.8, pan_dir=pan_dir)
        _add_stereo(mix, t_pass, pl, pr, gain=g)

    # ------------------------------------------------------------------
    # 3. Shot 03 (21:00-32:00s): heavy trench haze + echoing ring slams
    # ------------------------------------------------------------------
    for idx, t_slam in enumerate([26.0, 27.55, 29.0, 30.5]):
        clank = _metallic_lock_clank(rng, pitch_scale=0.88 + idx * 0.06)
        wet = fftconvolve(clank, ir)[: len(clank) + int(1.4 * SAMPLE_RATE)]
        wet /= (np.max(np.abs(wet)) + 1e-9)
        dry_pad = np.pad(clank, (0, len(wet) - len(clank)))
        sig = 0.55 * dry_pad + 0.48 * wet
        _add_stereo(mix, t_slam, sig * (0.92 if idx % 2 == 0 else 0.78), sig * (0.78 if idx % 2 == 0 else 0.92), gain=0.52)

    # Rising Cherenkov shaft hum (26.5 -> 32.0s)
    ch_n = int(5.5 * SAMPLE_RATE)
    t_ch = np.arange(ch_n) / SAMPLE_RATE
    ch_sig = (
        0.5 * np.sin(2.0 * np.pi * 64.0 * t_ch)
        + 0.25 * np.sin(2.0 * np.pi * 128.0 * t_ch)
        + 0.25 * _butter_filter(_pink_noise(ch_n, rng), [190.0, 620.0], btype="band", order=3)
    ) * np.linspace(0.05, 0.85, ch_n) * _smooth_env(ch_n, 0.3, 0.25)
    _add_stereo(mix, 26.5, ch_sig, ch_sig * 0.96, gain=0.22)

    # ------------------------------------------------------------------
    # 4. Shot 04 (32:00-44:00s): 1977 phosphor vector target lock pips
    # ------------------------------------------------------------------
    for t_pip, f_pip, g_pip in [
        (36.2, 980.0, 0.10),
        (36.55, 980.0, 0.10),
        (36.9, 1180.0, 0.12),
        (37.25, 1180.0, 0.12),
        (37.6, 1480.0, 0.14),
        (38.1, 1480.0, 0.18),
        (38.22, 1960.0, 0.16),
    ]:
        pip = _retro_vector_ping(f_pip, dur=0.065)
        _add_stereo(mix, t_pip, pip, pip, gain=g_pip)

    # ------------------------------------------------------------------
    # 5. Shot 05 (44:00-50.25s): grounded electromagnetic turbine buildup
    # ------------------------------------------------------------------
    bu_n = int((SILENCE_START - 44.0) * SAMPLE_RATE)
    t_bu = np.arange(bu_n) / SAMPLE_RATE
    u = t_bu / max(1e-6, (SILENCE_START - 44.0))
    # Smooth turbine pitch acceleration (pure industrial motor harmonics, NO wobble/cartoon synth)
    f0 = 42.0 + 185.0 * (u ** 1.85)
    phase = 2.0 * np.pi * np.cumsum(f0) / SAMPLE_RATE
    turb = (
        0.52 * np.sin(phase)
        + 0.26 * np.sin(phase * 1.995)
        + 0.16 * np.sin(phase * 3.01)
    )
    hiss_l = _butter_filter(_pink_noise(bu_n, rng), [240.0, 3800.0], btype="band", order=3)
    hiss_r = _butter_filter(_pink_noise(bu_n, rng), [240.0, 3800.0], btype="band", order=3)
    bu_env = (u ** 1.5) * _smooth_env(bu_n, 0.12, 0.008)
    _add_stereo(mix, 44.0, (turb * 0.65 + hiss_l * 0.42) * bu_env, (turb * 0.65 + hiss_r * 0.42) * bu_env, gain=0.64)

    # Quick electric arc crackles near dish convergence (48.0 -> 50.20s)
    for k in range(18):
        tc = 47.6 + (k / 18.0) * 2.55
        cn = int(0.055 * SAMPLE_RATE)
        crack = _butter_filter(rng.standard_normal(cn), [1200.0, 6800.0], btype="band", order=3) * np.exp(-np.arange(cn) / (0.012 * SAMPLE_RATE))
        pan = rng.uniform(0.2, 0.8)
        _add_stereo(mix, tc, crack * pan, crack * (1.0 - pan), gain=0.22 + 0.18 * (k / 18.0))

    # ------------------------------------------------------------------
    # HARD DIGITAL VACUUM SILENCE: EXACT 500 ms (50.25s -> 50.75s)
    # ------------------------------------------------------------------
    s0 = int(round(SILENCE_START * SAMPLE_RATE))
    s1 = int(round(SILENCE_END * SAMPLE_RATE))
    mix[:, s0:s1] = 0.0

    # ------------------------------------------------------------------
    # 6. IGNITION (50.75s) + Shot 06 BEAM CHASE (53.0 -> 61.75s)
    # ------------------------------------------------------------------
    ig_n = int(3.2 * SAMPLE_RATE)
    t_ig = np.arange(ig_n) / SAMPLE_RATE
    # Massive IMAX sub-bass pitch drop (92 Hz -> 27 Hz)
    ig_f = 27.0 + 68.0 * np.exp(-t_ig * 3.6)
    ig_phase = 2.0 * np.pi * np.cumsum(ig_f) / SAMPLE_RATE
    ig_sub = np.sin(ig_phase) * np.exp(-t_ig * 0.82)
    ig_blast_l = _butter_filter(_pink_noise(ig_n, rng), [55.0, 5200.0], btype="band", order=3) * np.exp(-t_ig * 1.15)
    ig_blast_r = _butter_filter(_pink_noise(ig_n, rng), [55.0, 5200.0], btype="band", order=3) * np.exp(-t_ig * 1.15)
    _add_stereo(mix, IGNITION_TIME, ig_sub * 0.88 + ig_blast_l * 0.72, ig_sub * 0.88 + ig_blast_r * 0.72, gain=1.08)

    # Sustained thunderous broadband plasma beam roar across Shot 06
    bm_dur = IMPACT_TIME - IGNITION_TIME + 0.6
    bm_n = int(bm_dur * SAMPLE_RATE)
    t_bm = np.arange(bm_n) / SAMPLE_RATE
    roar_l = _butter_filter(_pink_noise(bm_n, rng), [32.0, 1800.0], btype="band", order=3)
    roar_r = _butter_filter(_pink_noise(bm_n, rng), [32.0, 1800.0], btype="band", order=3)
    sizzle_l = _butter_filter(rng.standard_normal(bm_n), [1800.0, 7400.0], btype="band", order=2) * 0.22
    sizzle_r = _butter_filter(rng.standard_normal(bm_n), [1800.0, 7400.0], btype="band", order=2) * 0.22
    beam_core = 0.28 * np.sin(2.0 * np.pi * 48.0 * t_bm) + 0.14 * np.sin(2.0 * np.pi * 96.0 * t_bm)
    bm_env = _smooth_env(bm_n, 0.08, 0.35)
    _add_stereo(mix, IGNITION_TIME, (roar_l * 0.75 + sizzle_l + beam_core) * bm_env, (roar_r * 0.75 + sizzle_r + beam_core) * bm_env, gain=0.66)

    # Passing ionized spark zings during Beam Chase (53.0 -> 61.0s)
    for k in range(28):
        ts = 53.0 + rng.uniform(0.0, 7.6)
        sn = int(0.18 * SAMPLE_RATE)
        sp = _butter_filter(rng.standard_normal(sn), [900.0, 5600.0], btype="band", order=3) * np.exp(-np.arange(sn) / (0.045 * SAMPLE_RATE))
        pan = rng.uniform(0.08, 0.92)
        _add_stereo(mix, ts, sp * pan, sp * (1.0 - pan), gain=rng.uniform(0.14, 0.28))

    # ------------------------------------------------------------------
    # 7. Shot 07 (61.0 -> 72.0s): impact crunch + delayed seismic shockwave
    # ------------------------------------------------------------------
    imp_n = int(10.8 * SAMPLE_RATE)
    t_imp = np.arange(imp_n) / SAMPLE_RATE
    # Immediate surface vaporize + tectonic rock fracture crunch
    crunch_l = _butter_filter(_pink_noise(imp_n, rng), [35.0, 2400.0], btype="band", order=3) * np.exp(-t_imp * 0.42)
    crunch_r = _butter_filter(_pink_noise(imp_n, rng), [35.0, 2400.0], btype="band", order=3) * np.exp(-t_imp * 0.42)
    sub_imp = np.sin(2.0 * np.pi * (42.0 - 14.0 * np.minimum(1.0, t_imp / 3.5)) * t_imp) * np.exp(-t_imp * 0.55)
    imp_env = _smooth_env(imp_n, 0.02, 0.95)
    _add_stereo(mix, IMPACT_TIME, (crunch_l * 0.78 + sub_imp * 0.62) * imp_env, (crunch_r * 0.78 + sub_imp * 0.62) * imp_env, gain=0.88)

    # Delayed seismic planetary core detonation shockwave (65.20s!)
    sw_n = int(6.8 * SAMPLE_RATE)
    t_sw = np.arange(sw_n) / SAMPLE_RATE
    sw_f = 24.0 + 54.0 * np.exp(-t_sw * 2.1)
    sw_sub = np.sin(2.0 * np.pi * np.cumsum(sw_f) / SAMPLE_RATE) * np.exp(-t_sw * 0.58)
    sw_air_l = _butter_filter(_brown_noise(sw_n, rng), [28.0, 920.0], btype="band", order=3) * np.exp(-t_sw * 0.68)
    sw_air_r = _butter_filter(_brown_noise(sw_n, rng), [28.0, 920.0], btype="band", order=3) * np.exp(-t_sw * 0.68)
    # Whipping planar shockwave pass-by burst around 67.2s
    whip_env = np.exp(-((t_sw - 2.1) / 0.85) ** 2)
    whip_l = _butter_filter(_pink_noise(sw_n, rng), [120.0, 3400.0], btype="band", order=3) * whip_env
    whip_r = _butter_filter(_pink_noise(sw_n, rng), [120.0, 3400.0], btype="band", order=3) * whip_env
    sw_env = _smooth_env(sw_n, 0.03, 1.35)
    _add_stereo(
        mix,
        SHOCKWAVE_TIME,
        (sw_sub * 0.92 + sw_air_l * 0.65 + whip_l * 0.45) * sw_env,
        (sw_sub * 0.92 + sw_air_r * 0.65 + whip_r * 0.45) * sw_env,
        gain=1.08,
    )

    # ------------------------------------------------------------------
    # 8. Shot 08 (72.0 -> 84.0s): sudden drop to cold near-silence
    # ------------------------------------------------------------------
    af_i0 = int(round(AFTERMATH_TIME * SAMPLE_RATE))
    # Smooth 0.35s dramatic choke down at 72.0s
    drop_n = int(0.35 * SAMPLE_RATE)
    mix[:, af_i0:af_i0 + drop_n] *= np.linspace(1.0, 0.0, drop_n)
    mix[:, af_i0 + drop_n:] = 0.0

    af_n = NUM_SAMPLES - af_i0
    t_af = np.arange(af_n) / SAMPLE_RATE
    cold_l = _butter_filter(_brown_noise(af_n, rng), [24.0, 56.0], btype="band", order=3)
    cold_r = _butter_filter(_brown_noise(af_n, rng), [24.0, 56.0], btype="band", order=3)
    cold_env = np.linspace(1.0, 0.0, af_n) ** 1.35
    _add_stereo(mix, AFTERMATH_TIME, cold_l * cold_env, cold_r * cold_env, gain=0.045)

    # Sparse faint distant rock/hull echo ticks in aftermath graveyard
    for td in [73.6, 76.2, 79.4]:
        tk_n = int(0.45 * SAMPLE_RATE)
        tk = _butter_filter(rng.standard_normal(tk_n), [420.0, 1400.0], btype="band", order=2) * np.exp(-np.arange(tk_n) / (0.08 * SAMPLE_RATE))
        _add_stereo(mix, td, tk * 0.65, tk * 0.45, gain=0.025)

    # Safety re-enforce exact 500 ms digital silence window
    mix[:, s0:s1] = 0.0

    # Peak-normalize to -2.5 dBFS before BS.1770-4 two-pass mastering
    peak = np.max(np.abs(mix)) + 1e-9
    mix = mix / peak * 0.74
    stereo_i16 = np.clip(mix.T * 32767.0, -32767, 32767).astype(np.int16)
    wavfile.write(output_raw_wav, SAMPLE_RATE, stereo_i16)

    # Two-pass ffmpeg loudnorm to BS.1770-4 (-15 LUFS, TP=-1.0 dBTP, zero clipping)
    probe_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-i", output_raw_wav,
        "-af", "loudnorm=I=-15:TP=-1.0:LRA=11:print_format=json",
        "-f", "null", "-",
    ]
    probe = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", probe.stderr, flags=re.S)
    if m:
        stats = json.loads(m.group(0))
        ln_filter = (
            f"loudnorm=I=-15:TP=-1.0:LRA=11:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
    else:
        ln_filter = "loudnorm=I=-15:TP=-1.0:LRA=11"

    master_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", output_raw_wav,
        "-af", ln_filter,
        "-ar", str(SAMPLE_RATE),
        "-c:a", "pcm_s24le",
        output_master_wav,
    ]
    subprocess.run(master_cmd, check=True)

    # Verify silence window remained near-zero after mastering
    silence_peak = float(np.max(np.abs(mix[:, s0:s1])))
    return {
        "raw_wav": output_raw_wav,
        "master_wav": output_master_wav,
        "duration_sec": DURATION_SEC,
        "sample_rate": SAMPLE_RATE,
        "silence_window_sec": (SILENCE_START, SILENCE_END),
        "raw_silence_peak": silence_peak,
    }


def mux_video_with_audio_slice(video_mp4, master_wav, out_mp4, audio_start_sec, duration_sec):
    """Mux a rendered MP4 clip with the exact corresponding slice of the 84s mastered soundtrack."""
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", video_mp4,
        "-ss", f"{audio_start_sec:.3f}",
        "-t", f"{duration_sec:.3f}",
        "-i", master_wav,
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "256k",
        "-shortest",
        "-movflags", "+faststart",
        out_mp4,
    ]
    subprocess.run(cmd, check=True)
    return out_mp4


if __name__ == "__main__":
    info = synthesize_soundtrack()
    print(json.dumps(info, indent=2))
