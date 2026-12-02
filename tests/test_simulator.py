"""Birim testleri: RF koruma, ADC kuantalama, darbe sıkıştırma ve CFAR maskeleme."""

import unittest
import numpy as np

from radar_spike_sim import (
    adc_quantize,
    generate_reference_chirp,
    matched_filter,
    pin_limiter_and_lna,
    run_scenario,
)


class RadarSpikeSimTests(unittest.TestCase):
    def test_reference_chirp_unit_magnitude(self) -> None:
        chirp = generate_reference_chirp(fs=10e6, t_pulse=10e-6, bw=2e6)
        self.assertEqual(len(chirp), 100)
        np.testing.assert_allclose(np.abs(chirp), 1.0, atol=1e-12)

    def test_matched_filter_compresses_chirp_better_than_spike(self) -> None:
        chirp = generate_reference_chirp(fs=10e6, t_pulse=10e-6, bw=2e6)
        # Eşit tepe genlikli (1V) chirp vs tek örnekli 1V darbe
        buf_chirp = np.zeros(300, dtype=complex)
        buf_chirp[100:200] = chirp
        mf_chirp_pow, _ = matched_filter(buf_chirp, chirp)

        buf_spike = np.zeros(300, dtype=complex)
        buf_spike[150] = 1.0 + 0j
        mf_spike_pow, _ = matched_filter(buf_spike, chirp)

        self.assertGreater(np.max(mf_chirp_pow), 50.0 * np.max(mf_spike_pow))

    def test_pin_limiter_protects_lna_from_50v_spike(self) -> None:
        rx = np.zeros(200, dtype=complex)
        rx[50] = 50.0 + 0j

        _, peak_protected, damaged_protected = pin_limiter_and_lna(rx, fs=10e6, limiter_enabled=True)
        _, peak_unprotected, damaged_unprotected = pin_limiter_and_lna(rx, fs=10e6, limiter_enabled=False)

        self.assertFalse(damaged_protected)
        self.assertLess(peak_protected, 2.5)
        self.assertTrue(damaged_unprotected)
        self.assertAlmostEqual(peak_unprotected, 50.0)

    def test_adc_quantize_clips_to_vref(self) -> None:
        sig = np.array([-3.5 + 2.2j, 0.25 - 0.5j])
        q_sig, clipped_ratio = adc_quantize(sig, vref=1.0, bits=12)
        self.assertAlmostEqual(clipped_ratio, 0.5)
        self.assertLessEqual(np.max(np.abs(np.real(q_sig))), 1.0)
        self.assertLessEqual(np.max(np.abs(np.imag(q_sig))), 1.0)

    def test_scenarios_detect_normally_and_mask_without_limiter(self) -> None:
        normal = run_scenario("Normal", spike_voltage=0.0, limiter_enabled=True)
        self.assertTrue(normal.target_status[6.0]["detected"])
        self.assertTrue(normal.target_status[10.5]["detected"])
        self.assertFalse(normal.frontend.lna_damaged)

        unprotected = run_scenario(
            "Unprotected 50V",
            spike_voltage=50.0,
            spike_range_km=5.7,
            limiter_enabled=False,
        )
        self.assertTrue(unprotected.frontend.lna_damaged)
        self.assertFalse(unprotected.target_status[6.0]["detected"])
        self.assertTrue(unprotected.target_status[10.5]["detected"])


if __name__ == "__main__":
    unittest.main()
