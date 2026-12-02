"""
Radar Senaryo Motoru ve Çıktı Veri Yapıları.
"""

from dataclasses import dataclass
import numpy as np

from .dsp import ca_cfar_1d, generate_reference_chirp, matched_filter
from .frontend import FrontEndMetrics, adc_quantize, pin_limiter_and_lna

SPEED_OF_LIGHT = 3e8


@dataclass(frozen=True)
class TargetSpec:
    """Radar sahasındaki noktasal hedef tanımı."""

    range_km: float
    amplitude_v: float


@dataclass(frozen=True)
class RadarConfig:
    """Radar dalga biçimi, ön kat ve CFAR yapılandırması."""

    fs: float = 10e6
    t_window: float = 100e-6
    t_pulse: float = 10e-6
    bw: float = 2e6
    noise_std_v: float = 0.06
    adc_vref: float = 1.0
    adc_bits: int = 12
    limiter_clamp_v: float = 0.85
    limiter_recovery_us: float = 6.0
    lna_damage_threshold_v: float = 2.5
    cfar_train: int = 24
    cfar_guard: int = 6
    cfar_pfa: float = 1e-4


@dataclass
class ScenarioResult:
    """Tek bir simülasyon koşusunun tüm zaman/menzil dizileri ve özet metrikleri."""

    name: str
    ranges_km: np.ndarray
    rx_raw: np.ndarray
    adc_out: np.ndarray
    mf_db: np.ndarray
    cfar_db: np.ndarray
    detections: np.ndarray
    frontend: FrontEndMetrics
    target_status: dict[float, dict[str, float | bool]]
    false_alarm_bins: int


def run_scenario(
    name: str,
    spike_voltage: float = 0.0,
    spike_range_km: float = 5.7,
    spike_width_samples: int = 3,
    limiter_enabled: bool = True,
    targets: tuple[TargetSpec, ...] = (
        TargetSpec(range_km=6.0, amplitude_v=0.12),
        TargetSpec(range_km=10.5, amplitude_v=0.15),
    ),
    config: RadarConfig = RadarConfig(),
    seed: int = 42,
) -> ScenarioResult:
    """Verilen darbe ve hedef parametreleriyle uçtan uca radar zincirini koşturur."""
    rng = np.random.default_rng(seed)
    n_samples = int(round(config.t_window * config.fs))
    t = np.arange(n_samples) / config.fs
    ranges_km = (t * SPEED_OF_LIGHT / 2.0) / 1e3

    ref_chirp = generate_reference_chirp(config.fs, config.t_pulse, config.bw)
    n_pulse = len(ref_chirp)

    # 1. Termal gürültü + gerçek hedef ekoları
    rx = (
        config.noise_std_v
        * (rng.standard_normal(n_samples) + 1j * rng.standard_normal(n_samples))
        / np.sqrt(2.0)
    )

    for tg in targets:
        delay_idx = int(round((2.0 * tg.range_km * 1e3 / SPEED_OF_LIGHT) * config.fs))
        start = delay_idx - n_pulse // 2
        end = start + n_pulse
        if 0 <= start and end <= n_samples:
            rx[start:end] += tg.amplitude_v * ref_chirp

    # 2. Yüksek voltajlı darbe (Spike) enjeksiyonu
    if spike_voltage > 0.0:
        spike_idx = int(round((2.0 * spike_range_km * 1e3 / SPEED_OF_LIGHT) * config.fs))
        for k in range(spike_width_samples):
            if 0 <= spike_idx + k < n_samples:
                decay = np.exp(-k / 1.5)
                rx[spike_idx + k] += spike_voltage * decay * (1.0 + 0.25j)

    peak_in = float(np.max(np.abs(rx)))

    # 3. RF Ön Kat (PIN Limiter + LNA) ve ADC
    front_out, peak_lna_in, lna_damaged = pin_limiter_and_lna(
        rx,
        fs=config.fs,
        limiter_enabled=limiter_enabled,
        clamp_v=config.limiter_clamp_v,
        recovery_us=config.limiter_recovery_us,
        lna_damage_threshold_v=config.lna_damage_threshold_v,
    )
    adc_out, clipped_ratio = adc_quantize(
        front_out, vref=config.adc_vref, bits=config.adc_bits
    )

    # 4. Uyumlu Filtre (Matched Filter) ve CA-CFAR
    mf_power, mf_db = matched_filter(adc_out, ref_chirp)
    cfar_thresh, cfar_db = ca_cfar_1d(
        mf_power,
        num_train=config.cfar_train,
        num_guard=config.cfar_guard,
        pfa=config.cfar_pfa,
    )
    detections = mf_power > cfar_thresh

    # 5. Hedef tespit ve yanlış alarm kontrolü
    target_status: dict[float, dict[str, float | bool]] = {}
    fa_mask = detections.copy()

    for tg in targets:
        mask = np.abs(ranges_km - tg.range_km) <= 0.15
        detected = bool(np.any(detections[mask]))
        margin_db = float(np.max(mf_db[mask] - cfar_db[mask]))
        target_status[tg.range_km] = {"detected": detected, "margin_db": margin_db}
        fa_mask[np.abs(ranges_km - tg.range_km) <= 0.25] = False

    return ScenarioResult(
        name=name,
        ranges_km=ranges_km,
        rx_raw=rx,
        adc_out=adc_out,
        mf_db=mf_db,
        cfar_db=cfar_db,
        detections=detections,
        frontend=FrontEndMetrics(
            peak_input_v=peak_in,
            peak_lna_in_v=peak_lna_in,
            lna_damaged=lna_damaged,
            adc_clipped_ratio=clipped_ratio,
        ),
        target_status=target_status,
        false_alarm_bins=int(np.sum(fa_mask)),
    )
