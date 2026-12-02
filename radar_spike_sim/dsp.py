"""
Sayısal Sinyal İşleme (DSP): LFM Dalga Biçimi, Matched Filter ve 1D CA-CFAR.
"""

import numpy as np
from scipy import signal


def generate_reference_chirp(fs: float, t_pulse: float, bw: float) -> np.ndarray:
    """Karmaşık tabanbant (complex baseband) LFM referans darbesi üretir."""
    n_pulse = int(round(t_pulse * fs))
    t_p = np.arange(n_pulse) / fs - (t_pulse / 2.0)
    k = bw / t_pulse
    return np.exp(1j * np.pi * k * (t_p ** 2))


def matched_filter(adc_signal: np.ndarray, ref_chirp: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    Darbe sıkıştırma (Pulse Compression / Matched Filter) uygular.
    Döndürür: (güç_doğrusal, güç_dB)
    """
    n_pulse = len(ref_chirp)
    mf_coeff = np.conj(ref_chirp[::-1]) / np.sqrt(n_pulse)
    mf_out = signal.convolve(adc_signal, mf_coeff, mode="same")
    mf_power = np.abs(mf_out) ** 2
    mf_db = 10.0 * np.log10(np.maximum(mf_power, 1e-10))
    return mf_power, mf_db


def ca_cfar_1d(
    power_profile: np.ndarray,
    num_train: int = 24,
    num_guard: int = 6,
    pfa: float = 1e-4,
) -> tuple[np.ndarray, np.ndarray]:
    """
    1-Boyutlu Hücre Ortalamalı CFAR (CA-CFAR) eşik vektörü hesaplar.
    Döndürür: (eşik_doğrusal, eşik_dB)
    """
    n_total = 2 * num_train
    alpha = n_total * (pfa ** (-1.0 / n_total) - 1.0)

    kernel = np.ones(2 * (num_train + num_guard) + 1)
    kernel[num_train : num_train + 2 * num_guard + 1] = 0.0
    kernel /= n_total

    noise_est = signal.convolve(power_profile, kernel, mode="same")
    norm = signal.convolve(np.ones_like(power_profile), kernel, mode="same")
    noise_est = noise_est / np.maximum(norm, 1e-6)

    thresh_pow = alpha * noise_est
    thresh_db = 10.0 * np.log10(np.maximum(thresh_pow, 1e-10))
    return thresh_pow, thresh_db
