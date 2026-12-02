"""
RF Ön Kat Modelleri: PIN Diyot Limiter, LNA Doyumu ve ADC Kuantalama.
"""

from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class FrontEndMetrics:
    """RF ön kat ve ADC donanım telemetrisi."""

    peak_input_v: float
    peak_lna_in_v: float
    lna_damaged: bool
    adc_clipped_ratio: float


def pin_limiter_and_lna(
    rx_signal: np.ndarray,
    fs: float,
    limiter_enabled: bool = True,
    clamp_v: float = 0.85,
    recovery_us: float = 6.0,
    lna_damage_threshold_v: float = 2.5,
) -> tuple[np.ndarray, float, bool]:
    """
    PIN Diyot Limiter ve LNA doyma davranışını modeller.

    - Yüksek voltajlı spike geldiğinde ilk anda kısa bir 'spike leakage' oluşur,
      ardından sinyal +/- clamp_v seviyesinde kırpılır.
    - Yüksek güçlü darbelerde PIN diyot toparlanma süresince (recovery time)
      hattı geçici olarak zayıflatır (kör bölge / dead-time etkisi).
    """
    peak_in = float(np.max(np.abs(rx_signal))) if len(rx_signal) > 0 else 0.0
    out = rx_signal.copy()

    if not limiter_enabled:
        lna_damaged = peak_in > lna_damage_threshold_v
        mag = np.abs(out)
        safe_mag = np.maximum(mag, 1e-12)
        scale = np.where(mag > 1e-12, np.tanh(mag / 2.0) * 2.0 / safe_mag, 1.0)
        return out * scale, peak_in, lna_damaged

    mag = np.abs(out)
    safe_mag = np.maximum(mag, 1e-12)
    over_idx = np.where(mag > clamp_v)[0]

    attenuation = np.ones_like(mag)
    if len(over_idx) > 0 and peak_in > 5.0:
        n_rec = max(1, int(recovery_us * 1e-6 * fs))
        for idx in over_idx:
            end_idx = min(len(attenuation), idx + n_rec)
            span = np.arange(end_idx - idx)
            env = 1.0 - 0.85 * np.exp(-span / max(1.0, n_rec / 2.5))
            attenuation[idx:end_idx] = np.minimum(attenuation[idx:end_idx], env)

    clamped_mag = np.minimum(mag, clamp_v)
    phase = np.where(mag > 1e-12, out / safe_mag, 0.0)
    protected = phase * clamped_mag * attenuation

    if len(over_idx) > 0:
        first = over_idx[0]
        leak_v = min(peak_in, clamp_v * 1.35)
        protected[first] = phase[first] * leak_v

    peak_after_limiter = float(np.max(np.abs(protected)))
    lna_damaged = peak_after_limiter > lna_damage_threshold_v
    return protected, peak_after_limiter, lna_damaged


def adc_quantize(
    sig: np.ndarray,
    vref: float = 1.0,
    bits: int = 12,
) -> tuple[np.ndarray, float]:
    """Karmaşık I/Q sinyali +/- vref aralığında kırpar ve bits çözünürlükle kuantalar."""
    levels = 2 ** (bits - 1) - 1
    i_raw = np.real(sig)
    q_raw = np.imag(sig)

    clipped_ratio = float(np.mean((np.abs(i_raw) >= vref) | (np.abs(q_raw) >= vref)))

    i_clip = np.clip(i_raw, -vref, vref)
    q_clip = np.clip(q_raw, -vref, vref)

    i_q = np.round(i_clip / vref * levels) / levels * vref
    q_q = np.round(q_clip / vref * levels) / levels * vref
    return i_q + 1j * q_q, clipped_ratio
