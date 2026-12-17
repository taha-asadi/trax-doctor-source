import io
import math
import struct
import wave
from dataclasses import dataclass

import numpy as np


@dataclass
class AudioProfile:
    filename: str
    format: str
    duration_seconds: float
    sample_rate: int
    channels: int
    bit_depth: int
    rms_dbfs: float
    peak_dbfs: float
    low_energy_pct: float    # 20–250 Hz
    mid_energy_pct: float    # 250 Hz–4 kHz
    high_energy_pct: float   # 4 kHz–20 kHz
    bass_heaviness: float    # 0–10 normalised
    stereo_width: float      # 0 (mono) → 1 (full stereo)
    # Industry-standard loudness metrics (filled by _compute_loudness_metrics)
    integrated_lufs: float = float("nan")     # ITU-R BS.1770 integrated loudness
    true_peak_dbtp: float  = float("nan")     # 4× oversampled true peak
    phase_correlation: float = float("nan")   # L/R correlation: 1=mono, 0=uncorr, -1=phase-cancelled
    dynamic_range_lu: float  = float("nan")   # max − min short-term LUFS over 3-s windows
    short_term_lufs_min: float = float("nan")
    short_term_lufs_max: float = float("nan")


def analyze_audio_file(file_bytes: bytes, filename: str) -> AudioProfile:
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext == "wav":
        return _analyze_wav(file_bytes, filename)
    if ext == "mp3":
        return _analyze_mp3(file_bytes, filename)
    raise ValueError(f"Unsupported format: .{ext}")


# ── WAV ──────────────────────────────────────────────────────────────────────

def _analyze_wav(file_bytes: bytes, filename: str) -> AudioProfile:
    # Try Python's wave module first — handles PCM integer (format 1) cleanly.
    try:
        with wave.open(io.BytesIO(file_bytes)) as w:
            n_channels = w.getnchannels()
            sampwidth  = w.getsampwidth()
            framerate  = w.getframerate()
            n_frames   = w.getnframes()
            raw        = w.readframes(n_frames)
        bit_depth = sampwidth * 8
        duration  = n_frames / framerate
        samples   = _decode_pcm(raw, bit_depth)
        return _build_profile(samples, n_channels, framerate, bit_depth, duration, "wav", filename)
    except wave.Error:
        pass  # Non-PCM format (e.g. format 3 IEEE float, extensible) — fall through.

    # Manual RIFF/WAVE header parse for everything else.
    info       = _parse_wav_header(file_bytes)
    fmt        = info["format_tag"]
    n_channels = info["n_channels"]
    sample_rate = info["sample_rate"]
    bps        = info["bits_per_sample"]
    raw        = info["pcm_data"]

    if raw is None:
        raise ValueError("WAV file contains no data chunk")

    if fmt == 3:        # IEEE float (common Ableton export)
        dtype   = np.float32 if bps == 32 else np.float64
        samples = np.frombuffer(raw, dtype=dtype).astype(np.float32)
        # Float WAVs are nominally -1.0..1.0; clip for safety without rescaling.
        samples = np.clip(samples, -1.0, 1.0)
    elif fmt == 1:      # PCM integer (shouldn't reach here, but safe fallback)
        samples = _decode_pcm(raw, bps)
    else:
        # Best-effort: try interpreting as float32 and normalise.
        samples = np.frombuffer(raw, dtype=np.float32).copy()
        peak = float(np.max(np.abs(samples)))
        if peak > 1.0:
            samples /= peak

    duration = len(samples) / max(n_channels * sample_rate, 1)
    return _build_profile(samples, n_channels, sample_rate, bps, duration, "wav", filename)


def _parse_wav_header(data: bytes) -> dict:
    """Parse a RIFF/WAVE header manually.

    Supports format 1 (PCM), format 3 (IEEE float), and
    WAVE_FORMAT_EXTENSIBLE (0xFFFE) which stores the real format in the
    SubFormat GUID at bytes 24-25 of the fmt chunk.
    """
    if len(data) < 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("Not a valid RIFF/WAV file")

    pos      = 12
    fmt_body = None
    pcm_body = None

    while pos + 8 <= len(data):
        cid   = data[pos:pos+4]
        csize = struct.unpack_from("<I", data, pos + 4)[0]
        body  = data[pos+8: pos+8+csize]

        if cid == b"fmt ":
            fmt_body = body
        elif cid == b"data":
            pcm_body = body
            break   # audio payload found — stop scanning

        pos += 8 + csize + (csize & 1)  # RIFF pads odd-size chunks with one byte

    if not fmt_body or len(fmt_body) < 16:
        raise ValueError("Missing or truncated fmt chunk")

    format_tag  = struct.unpack_from("<H", fmt_body,  0)[0]
    n_channels  = struct.unpack_from("<H", fmt_body,  2)[0]
    sample_rate = struct.unpack_from("<I", fmt_body,  4)[0]
    bps         = struct.unpack_from("<H", fmt_body, 14)[0]

    # WAVE_FORMAT_EXTENSIBLE: the real format lives in the SubFormat GUID
    # at bytes 24-25 of the fmt chunk (first two bytes of the GUID = format code).
    if format_tag == 0xFFFE and len(fmt_body) >= 26:
        format_tag = struct.unpack_from("<H", fmt_body, 24)[0]

    return {
        "format_tag":     format_tag,
        "n_channels":     n_channels,
        "sample_rate":    sample_rate,
        "bits_per_sample": bps,
        "pcm_data":       pcm_body,
    }


def _decode_pcm(raw: bytes, bit_depth: int) -> np.ndarray:
    if bit_depth == 16:
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if bit_depth == 32:
        return np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2_147_483_648.0
    if bit_depth == 24:
        # Pack 3-byte little-endian samples into signed 32-bit
        n = len(raw) // 3
        padded = np.zeros(n * 4, dtype=np.uint8)
        raw_arr = np.frombuffer(raw[:n * 3], dtype=np.uint8)
        padded[1::4] = raw_arr[0::3]
        padded[2::4] = raw_arr[1::3]
        padded[3::4] = raw_arr[2::3]
        s32 = np.frombuffer(padded.tobytes(), dtype=np.int32) >> 8
        return s32.astype(np.float32) / 8_388_608.0
    # Fallback: treat as 16-bit (truncate odd trailing byte)
    n = (len(raw) // 2) * 2
    return np.frombuffer(raw[:n], dtype=np.int16).astype(np.float32) / 32768.0


# ── MP3 ──────────────────────────────────────────────────────────────────────

def _analyze_mp3(file_bytes: bytes, filename: str) -> AudioProfile:
    try:
        from pydub import AudioSegment  # requires ffmpeg
        audio    = AudioSegment.from_file(io.BytesIO(file_bytes), format="mp3")
        raw      = np.array(audio.get_array_of_samples(), dtype=np.float32)
        sw       = audio.sample_width
        raw     /= (2 ** (sw * 8 - 1))
        duration = len(audio) / 1000.0
        return _build_profile(raw, audio.channels, audio.frame_rate,
                               sw * 8, duration, "mp3", filename)
    except ImportError:
        pass

    # Fallback: mutagen for metadata, no waveform analysis
    try:
        from mutagen.mp3 import MP3
        info = MP3(io.BytesIO(file_bytes)).info
        return AudioProfile(
            filename=filename, format="mp3",
            duration_seconds=info.length,
            sample_rate=info.sample_rate, channels=2,
            bit_depth=16,
            rms_dbfs=float("nan"), peak_dbfs=float("nan"),
            low_energy_pct=float("nan"), mid_energy_pct=float("nan"),
            high_energy_pct=float("nan"),
            bass_heaviness=float("nan"), stereo_width=float("nan"),
        )
    except Exception as exc:
        raise RuntimeError(
            "MP3 analysis requires either pydub+ffmpeg or mutagen. "
            "Install with: pip install pydub mutagen"
        ) from exc


# ── Core signal analysis ──────────────────────────────────────────────────────

def _build_profile(samples: np.ndarray, n_channels: int, sample_rate: int,
                   bit_depth: int, duration: float, fmt: str, filename: str) -> AudioProfile:
    rms  = float(np.sqrt(np.mean(samples ** 2))) if samples.size else 0.0
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0

    rms_dbfs  = 20 * math.log10(max(rms,  1e-10))
    peak_dbfs = 20 * math.log10(max(peak, 1e-10))

    mono = _to_mono(samples, n_channels)
    low_pct, mid_pct, high_pct = _frequency_bands(mono, sample_rate)
    bass_heaviness = round(min(10.0, low_pct / 10.0), 1)
    stereo_width   = _stereo_width(samples, n_channels)

    # ITU-R BS.1770 LUFS, ISP-aware true peak, phase correlation, dynamic range
    loud = _compute_loudness_metrics(samples, n_channels, sample_rate)

    return AudioProfile(
        filename=filename, format=fmt,
        duration_seconds=round(duration, 2),
        sample_rate=sample_rate, channels=n_channels, bit_depth=bit_depth,
        rms_dbfs=round(rms_dbfs, 1), peak_dbfs=round(peak_dbfs, 1),
        low_energy_pct=round(low_pct, 1),
        mid_energy_pct=round(mid_pct, 1),
        high_energy_pct=round(high_pct, 1),
        bass_heaviness=bass_heaviness,
        stereo_width=round(stereo_width, 3),
        integrated_lufs=loud["integrated_lufs"],
        true_peak_dbtp=loud["true_peak_dbtp"],
        phase_correlation=loud["phase_correlation"],
        dynamic_range_lu=loud["dynamic_range_lu"],
        short_term_lufs_min=loud["short_term_lufs_min"],
        short_term_lufs_max=loud["short_term_lufs_max"],
    )


# ── Loudness measurement ─────────────────────────────────────────────────────

_NAN = float("nan")


def _safe_round(v: float, n: int = 1) -> float:
    return round(v, n) if not (math.isnan(v) or math.isinf(v)) else _NAN


def _compute_loudness_metrics(samples: np.ndarray, n_channels: int,
                              sample_rate: int) -> dict:
    """Return integrated LUFS, true-peak dBTP, phase correlation, dynamic range LU.

    Uses pyloudnorm (ITU-R BS.1770-4 Meter) for LUFS, scipy.signal.resample_poly
    for 4× oversampled true peak, and numpy.corrcoef for L/R phase correlation.
    All metrics return NaN on failure so the rest of the pipeline degrades gracefully.
    """
    out = {
        "integrated_lufs":     _NAN,
        "true_peak_dbtp":      _NAN,
        "phase_correlation":   _NAN,
        "dynamic_range_lu":    _NAN,
        "short_term_lufs_min": _NAN,
        "short_term_lufs_max": _NAN,
    }
    if samples.size == 0:
        return out

    # Reshape to (n_samples, n_channels) for pyloudnorm; pyloudnorm needs float
    if n_channels >= 2:
        try:
            frames = samples.reshape(-1, n_channels).astype(np.float32, copy=False)
        except ValueError:
            frames = samples.astype(np.float32, copy=False).reshape(-1, 1)
        L = frames[:, 0]
        R = frames[:, 1] if frames.shape[1] >= 2 else frames[:, 0]
        # Phase correlation — Pearson L/R; mono content yields ~1.0
        try:
            if L.size > 1 and float(np.std(L)) > 1e-9 and float(np.std(R)) > 1e-9:
                out["phase_correlation"] = _safe_round(float(np.corrcoef(L, R)[0, 1]), 3)
            else:
                out["phase_correlation"] = 1.0  # silent / DC channels — treat as mono
        except Exception:
            out["phase_correlation"] = _NAN
        lufs_input = frames
    else:
        lufs_input = samples.astype(np.float32, copy=False)
        out["phase_correlation"] = 1.0  # mono file — perfectly correlated with itself

    # Integrated LUFS
    try:
        import pyloudnorm as pyln
        meter = pyln.Meter(sample_rate)
        lufs = float(meter.integrated_loudness(lufs_input))
        if math.isinf(lufs):
            lufs = _NAN  # pyloudnorm returns -inf for silence
        out["integrated_lufs"] = _safe_round(lufs, 1)
    except Exception:
        pass

    # 4× oversampled true peak (dBTP). scipy.signal.resample_poly is ITU-recommended.
    try:
        from scipy.signal import resample_poly
        # Upsample each channel and take the global max-abs.
        # Stereo input: samples is interleaved 1-D → mono via reshape mean? No —
        # we want the loudest sample anywhere in either channel.
        if n_channels >= 2 and samples.size >= n_channels:
            frames = samples.reshape(-1, n_channels)
            up_max = 0.0
            for ch in range(min(n_channels, 2)):
                up = resample_poly(frames[:, ch], 4, 1)
                up_max = max(up_max, float(np.max(np.abs(up))))
        else:
            up = resample_poly(samples, 4, 1)
            up_max = float(np.max(np.abs(up)))
        out["true_peak_dbtp"] = _safe_round(20 * math.log10(max(up_max, 1e-10)), 2)
    except Exception:
        # Fallback: report sample peak (under-estimates true peak by ~0.5–1 dB)
        sp = float(np.max(np.abs(samples)))
        out["true_peak_dbtp"] = _safe_round(20 * math.log10(max(sp, 1e-10)), 2)

    # Short-term LUFS over 3-second windows for dynamic range (LU)
    st_min, st_max = _short_term_lufs_range(lufs_input, sample_rate)
    out["short_term_lufs_min"] = _safe_round(st_min, 1)
    out["short_term_lufs_max"] = _safe_round(st_max, 1)
    if not (math.isnan(st_min) or math.isnan(st_max)):
        out["dynamic_range_lu"] = _safe_round(st_max - st_min, 1)

    return out


def _short_term_lufs_range(lufs_input: np.ndarray, sample_rate: int) -> tuple[float, float]:
    """Sliding 3-second-window LUFS, 1-second hop. Returns (min, max).

    pyloudnorm's Meter accepts a custom block_size, so we re-instantiate per window.
    """
    try:
        import pyloudnorm as pyln
    except Exception:
        return _NAN, _NAN

    n = lufs_input.shape[0]
    win = int(3.0 * sample_rate)
    hop = int(1.0 * sample_rate)
    if n < win:
        # Track shorter than 3 s — only one valid window, no range to measure.
        try:
            meter = pyln.Meter(sample_rate, block_size=max(0.4, n / sample_rate * 0.9))
            v = float(meter.integrated_loudness(lufs_input))
            if math.isinf(v) or math.isnan(v):
                return _NAN, _NAN
            return v, v
        except Exception:
            return _NAN, _NAN

    meter = pyln.Meter(sample_rate)
    vals: list[float] = []
    for start in range(0, n - win + 1, hop):
        chunk = lufs_input[start:start + win]
        try:
            v = float(meter.integrated_loudness(chunk))
            if not (math.isinf(v) or math.isnan(v)):
                vals.append(v)
        except Exception:
            continue
    if not vals:
        return _NAN, _NAN
    return float(min(vals)), float(max(vals))


def _to_mono(samples: np.ndarray, n_channels: int) -> np.ndarray:
    if n_channels <= 1 or samples.size == 0:
        return samples
    return samples.reshape(-1, n_channels).mean(axis=1)


def _frequency_bands(mono: np.ndarray, sample_rate: int) -> tuple[float, float, float]:
    if mono.size == 0:
        return 33.3, 33.3, 33.3
    # Analyse a representative 65536-sample window from the middle of the file
    chunk = 65536
    n = len(mono)
    if n > chunk:
        start = n // 2 - chunk // 2
        window = mono[start: start + chunk]
    else:
        window = mono

    mags  = np.abs(np.fft.rfft(window))
    freqs = np.fft.rfftfreq(len(window), 1.0 / sample_rate)
    power = mags ** 2
    total = power.sum() + 1e-12

    low  = float(power[freqs <  250].sum()                          / total * 100)
    mid  = float(power[(freqs >= 250) & (freqs < 4000)].sum()       / total * 100)
    high = float(power[freqs >= 4000].sum()                         / total * 100)
    return low, mid, high


def detect_audio_mode(profile: "AudioProfile") -> str:
    """Heuristic: is this a finished master or a pre-master mixdown?

    LUFS-based (preferred — industry standard):
        master:  integrated LUFS ≥ −10 (competitive loudness war territory)
                 OR true-peak ≥ 0 dBTP (already at distribution ceiling)
        mixdown: integrated LUFS < −16 (headroom intact for mastering)

    Falls back to dBFS heuristics when LUFS is NaN (mp3 mutagen-only path,
    pre-pyloudnorm sessions, etc.).
    """
    lufs = profile.integrated_lufs
    tp   = profile.true_peak_dbtp
    if not math.isnan(lufs):
        if not math.isnan(tp) and tp >= 0.0:
            return "master"
        if lufs >= -10.0:
            return "master"
        if lufs < -16.0:
            return "mixdown"
        # -16 ≤ LUFS < -10 is the in-between zone — lean on dBFS peak as tiebreaker.

    if math.isnan(profile.peak_dbfs) or math.isnan(profile.rms_dbfs):
        return "mixdown"
    peak = profile.peak_dbfs
    rms  = profile.rms_dbfs
    if peak >= 0.0:
        return "master"
    if peak >= -0.3 and rms >= -12.0:
        return "master"
    if peak < -3.0 or rms < -16.0:
        return "mixdown"
    return "mixdown"


def _stereo_width(samples: np.ndarray, n_channels: int) -> float:
    if n_channels < 2 or samples.size < 2:
        return 0.0
    frames = samples.reshape(-1, n_channels)
    L, R = frames[:, 0], frames[:, 1]
    M = (L + R) / 2
    S = (L - R) / 2
    m_pwr = float(np.mean(M ** 2))
    s_pwr = float(np.mean(S ** 2))
    total = m_pwr + s_pwr
    return round(s_pwr / total, 3) if total > 1e-12 else 0.0
