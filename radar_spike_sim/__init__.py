"""
radar_spike_sim: Radar Alıcısı Yüksek Voltajlı Darbe (Spike) Simülatörü.
"""

from .dsp import ca_cfar_1d, generate_reference_chirp, matched_filter
from .frontend import FrontEndMetrics, adc_quantize, pin_limiter_and_lna
from .simulator import RadarConfig, ScenarioResult, TargetSpec, run_scenario

__all__ = [
    "RadarConfig",
    "TargetSpec",
    "FrontEndMetrics",
    "ScenarioResult",
    "generate_reference_chirp",
    "pin_limiter_and_lna",
    "adc_quantize",
    "matched_filter",
    "ca_cfar_1d",
    "run_scenario",
]

__version__ = "0.1.0"
