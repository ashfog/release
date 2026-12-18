"""Per-cue treatment for 24 kHz mono speech, preserving the recorded pauses."""

from numbers import Real
import subprocess

import numpy as np
from scipy import ndimage, signal

from .music import RATE

_WINDOW = RATE // 100  # 10 ms


def _detail(y, mandarin):
    """Soften quiet inhalations and level each line without cutting words."""
    n = len(y) // _WINDOW
    rms = np.sqrt(np.mean(y[:n * _WINDOW].reshape(n, _WINDOW) ** 2, axis=1))
    # Mostly silent pickups can have an 87th percentile of zero.
    ref = max(float(np.percentile(rms, 87)), 1e-5)
    positions = np.arange(len(y)) / _WINDOW
    windows = np.arange(n)
    if mandarin:
        envelope = ndimage.maximum_filter1d(rms, 8)
        gain = np.clip((envelope / ref - .045) * 4.1, .38, 1.)
        y *= np.interp(positions, windows, ndimage.gaussian_filter1d(gain, 2.))
    power = np.sqrt(ndimage.gaussian_filter1d((rms / ref) ** 2, 5.))
    gain = np.clip((.08 + power) ** -.29, .57, 1.20)
    y *= np.interp(positions, windows, gain)
    y /= max(1e-5, np.sqrt(np.mean(y ** 2)))
    return np.tanh(y * .132) * .82


def _tempo(y, speed):
    command = [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-f", "f32le", "-ac", "1",
        "-ar", str(RATE), "-i", "pipe:0", "-af", f"atempo={speed:.9g}",
        "-f", "f32le", "pipe:1",
    ]
    try:
        raw = subprocess.check_output(command, input=y.astype("<f4", copy=False).tobytes())
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError("Changing dialogue speed requires a working ffmpeg with atempo") from exc
    return np.frombuffer(raw, dtype="<f4").astype("f4", copy=True)


def prepare(x, lang, speed=1.0):
    """Return a new float32 mono waveform. Input sample rate must be 24000 Hz.

    A speed of 1 keeps every input sample position. For other speeds, use the
    returned sample count for timing, as FFmpeg's atempo length is approximate.
    """
    if lang not in ("zh", "en"):
        raise ValueError("Dialogue language must be 'zh' or 'en'")
    if isinstance(speed, bool) or not isinstance(speed, Real) or not .9 <= speed <= 1.15:
        raise ValueError("Dialogue speed must be a number between 0.9 and 1.15")
    x = np.asarray(x)
    if (x.ndim != 1 or x.size < RATE // 5 or x.dtype.kind not in "iuf"
            or not np.isfinite(x).all()):
        raise ValueError("Expected at least 0.2 seconds of finite mono 24 kHz speech")
    x = x.astype("f4", copy=False)
    if not np.isfinite(x).all() or np.sqrt(np.mean(x.astype("f8") ** 2)) < 1e-5:
        raise ValueError("Silent or invalid speech clip")
    peak = np.max(np.abs(x))
    if peak > 1:
        x = x / peak
    cutoff = 66 if lang == "zh" else 69
    eq = signal.butter(2, cutoff, fs=RATE, output="sos", btype="highpass")
    y = signal.sosfilt(eq, x).astype("f4")
    y = _detail(y, lang == "zh")
    if speed != 1.0:
        y = _tempo(y, speed)
    if len(y) < 192 or not np.isfinite(y).all() or np.max(np.abs(y)) < 1e-5:
        raise ValueError("Speech processing produced invalid or silent audio")
    y[:80] *= np.linspace(0, 1, 80)
    y[-192:] *= np.linspace(1, 0, 192)
    return y
