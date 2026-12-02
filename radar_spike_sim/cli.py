"""
Komut Satırı Arayüzü (CLI) ve Çoklu Senaryo Görselleştiricisi.
"""

import argparse
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

from .simulator import RadarConfig, ScenarioResult, run_scenario


def print_report(results: list[ScenarioResult]) -> None:
    """Konsola okunaklı simülasyon telemetri raporu basar."""
    print("=" * 88)
    print("RADAR YÜKSEK VOLTAJLI DARBE (SPIKE) SİMÜLASYON RAPORU")
    print("=" * 88)
    for sc in results:
        fe = sc.frontend
        dmg_str = "EVET (LNA HASAR RİSKİ!)" if fe.lna_damaged else "Hayır (Güvende)"
        print(f"\n[{sc.name}]")
        print(f"  - Anten Girişi Tepe Gerilimi : {fe.peak_input_v:.2f} V")
        print(f"  - LNA Girişi Tepe Gerilimi   : {fe.peak_lna_in_v:.2f} V  | LNA Hasarı: {dmg_str}")
        print(f"  - ADC Kırpılma (Clipping)    : %{fe.adc_clipped_ratio * 100:.2f}")
        for idx, (r_km, st) in enumerate(sc.target_status.items(), start=1):
            det_str = "TESPİT EDİLDİ" if st["detected"] else "KAÇIRILDI (MASKELENDİ!)"
            print(f"  - Hedef {idx} ({r_km:4.1f} km)          : {det_str} (CFAR Marjı: {st['margin_db']:+.1f} dB)")
        print(f"  - Yanlış Alarm Hücre Sayısı  : {sc.false_alarm_bins}")


def save_comparison_plot(results: list[ScenarioResult], out_path: Path, adc_vref: float = 1.0) -> None:
    """Verilen senaryoların ADC ve Matched Filter/CFAR grafiklerini kaydeder."""
    n_rows = len(results)
    fig, axes = plt.subplots(n_rows, 2, figsize=(14, 3.3 * n_rows), sharex=True, squeeze=False)
    fig.suptitle(
        "Radar Sistemine Yüksek Voltajlı Spike Gönderildiğinde Çıkış Analizi",
        fontsize=13,
        fontweight="bold",
    )

    for row, sc in enumerate(results):
        r = sc.ranges_km
        ax_time = axes[row, 0]
        ax_mf = axes[row, 1]

        ax_time.plot(r, np.real(sc.adc_out), color="#2563eb", lw=0.9, label="ADC I-Kanalı (V)")
        ax_time.axhline(adc_vref, color="#dc2626", ls="--", lw=0.8, alpha=0.7, label="ADC Sınırı (±1V)")
        ax_time.axhline(-adc_vref, color="#dc2626", ls="--", lw=0.8, alpha=0.7)
        ax_time.set_ylim(-1.25, 1.25)
        ax_time.set_ylabel("Genlik (V)")
        ax_time.set_title(f"{sc.name} — ADC Çıkışı", fontsize=10)
        ax_time.grid(True, alpha=0.25)
        if row == 0:
            ax_time.legend(loc="upper right", fontsize=8)

        ax_mf.plot(r, sc.mf_db, color="#0f766e", lw=1.1, label="Matched Filter Çıkışı (dB)")
        ax_mf.plot(r, sc.cfar_db, color="#d97706", ls="--", lw=1.1, label="CA-CFAR Eşiği (dB)")
        for i, target_km in enumerate(sc.target_status.keys()):
            lbl = "Gerçek Hedefler" if (row == 0 and i == 0) else None
            ax_mf.axvline(target_km, color="#7c3aed", ls=":", lw=1.0, alpha=0.85, label=lbl)
        ax_mf.set_ylim(-35, 5)
        ax_mf.set_ylabel("Güç (dB)")
        ax_mf.set_title(f"{sc.name} — Sıkıştırılmış Çıkış & CFAR", fontsize=10)
        ax_mf.grid(True, alpha=0.25)
        if row == 0:
            ax_mf.legend(loc="upper right", fontsize=8)

    axes[-1, 0].set_xlabel("Menzil (km)")
    axes[-1, 1].set_xlabel("Menzil (km)")
    plt.tight_layout()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"\nGrafik kaydedildi: {out_path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Radar alıcısına yüksek voltajlı darbe (spike) enjeksiyonu simülatörü."
    )
    parser.add_argument(
        "--spike-v",
        type=float,
        default=None,
        help="Özel tekli senaryo için spike gerilimi (V). Belirtilmezse 4 standart karşılaştırma senaryosu koşar.",
    )
    parser.add_argument(
        "--spike-km",
        type=float,
        default=5.7,
        help="Spike darbesinin düştüğü görünür menzil (km, varsayılan: 5.7).",
    )
    parser.add_argument(
        "--no-limiter",
        action="store_true",
        help="PIN diyot limiter korumasını devre dışı bırakır.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("assets/radar_spike_analysis.png"),
        help="Kaydedilecek grafik dosyasının yolu (varsayılan: assets/radar_spike_analysis.png).",
    )
    parser.add_argument(
        "--no-plot",
        action="store_true",
        help="Grafik dosyası üretmeden yalnızca konsol raporunu yazdırır.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = RadarConfig()

    if args.spike_v is not None:
        lim_on = not args.no_limiter
        title = (
            f"Özel Senaryo: {args.spike_v:.1f}V Spike @ {args.spike_km:.1f} km "
            f"({'Limiter Aktif' if lim_on else 'Korumasız'})"
        )
        scenarios = [
            run_scenario(
                name=title,
                spike_voltage=args.spike_v,
                spike_range_km=args.spike_km,
                limiter_enabled=lim_on,
                config=cfg,
            )
        ]
        plot_list = scenarios
    else:
        scenarios = [
            run_scenario("1) Normal Çalışma (Spike Yok)", spike_voltage=0.0, spike_range_km=5.7, limiter_enabled=True, config=cfg),
            run_scenario("2) 50V Spike - Uzak Menzil (2.5 km) + PIN Limiter Aktif", spike_voltage=50.0, spike_range_km=2.5, limiter_enabled=True, config=cfg),
            run_scenario("3) 50V Spike - Hedefe Yakın (5.7 km) + PIN Limiter Aktif", spike_voltage=50.0, spike_range_km=5.7, limiter_enabled=True, config=cfg),
            run_scenario("4) 50V Spike - Korumasız (Limiter Kapalı)", spike_voltage=50.0, spike_range_km=5.7, limiter_enabled=False, config=cfg),
        ]
        plot_list = [scenarios[0], scenarios[2], scenarios[3]]

    print_report(scenarios)
    if not args.no_plot:
        save_comparison_plot(plot_list, args.output, adc_vref=cfg.adc_vref)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
