# Radar Yüksek Voltajlı Darbe (Spike) Simülatörü (`radar-spike-sim`)

LFM (*Linear Frequency Modulation* / Chirp) darbe sıkıştırmalı bir radar alıcısına **yüksek voltajlı darbe (spike)** geldiğinde donanım ön katının ve sayısal sinyal işleme (DSP) zincirinin nasıl tepki verdiğini uçtan uca simüle eden Python paketi ve etkileşimli web uygulaması.

![Radar Spike Analizi](assets/radar_spike_analysis.png)

---

## Mimari ve Sinyal Akışı

```text
Anten (Hedef Ekoları + Yüksek Voltajlı Spike + Termal Gürültü)
  │
  ▼
[1. PIN Diyot Limiter & LNA] ──► Spike Leakage + ±0.85V Kırpma + Recovery (Kör Bölge) Zayıflaması
  │
  ▼
[2. 12-bit I/Q ADC]          ──► ±1.0V Tam Ölçek Kırpılma (Clipping) ve Kuantalama
  │
  ▼
[3. Matched Filter]          ──► LFM Chirp Hedeflerini Sıkıştırır / Uyumsuz Spike'ı Platoya Yayar
  │
  ▼
[4. 1D CA-CFAR Dedektör]     ──► Uyarlamalı Gürültü Eşiği & Yakın Hedef Maskelenmesi Analizi
```

### Temel Fiziksel Bulgular

1. **Matched Filter Darbeyi Tekil Sahte Hedefe Dönüştürmez, Platoya Yayar:**  
   Gerçek hedef ekoları `10 µs` / `2 MHz` LFM faz geçmişine sahip olduğu için uyumlu filtrede keskin bir tepeye sıkışır (`Zaman × Bant Genişliği = 20`). Çok kısa süreli yüksek voltajlı spike ise chirp fazıyla korele olmadığından filtre çıkışında darbe süresi boyunca **yüksek taban gürültüsü platosuna** yayılır.
2. **PIN Diyot Limiter Koruması vs. Toparlanma Süresi (Recovery Time):**  
   * **Limiter Aktifken:** `50 V` darbe LNA'yı yakmadan güvenli seviyede sınırlanır; ancak diyotun toparlanma süresince (`~6 µs`) hemen arkasındaki hedef ekosu zayıflar (`6.0 km` hedefinin CFAR marjı `+9.5 dB`'den `+2.3 dB`'ye düşer).
   * **Limiter Kapalıyken:** LNA hasar eşiğini aşar (`50 V > 2.5 V`), ADC doyuma girer ve yayılan darbe enerjisi **CA-CFAR eşiğini yükselterek** yakın menzildeki gerçek hedefi (`6.0 km`) **maskeler (`-0.5 dB` ile kaçırılır)**.

---

## Proje Yapısı

```text
radar-spike-sim/
├── assets/
│   └── radar_spike_analysis.png   # Çoklu senaryo karşılaştırma grafiği
├── radar_spike_sim/
│   ├── frontend.py                # PIN diyot limiter, LNA doyumu ve 12-bit ADC modeli
│   ├── dsp.py                     # LFM referans chirp, Matched Filter ve 1D CA-CFAR
│   ├── simulator.py               # Senaryo motoru ve veri sınıfları
│   └── cli.py                     # Komut satırı arayüzü ve grafik üretici
├── web/
│   └── index.html                 # Sıfır bağımlılıklı etkileşimli tarayıcı simülatörü (GitHub Pages uyumlu)
├── tests/
│   └── test_simulator.py          # Birim testleri (unittest)
├── main.py                        # Hızlı çalıştırma betiği
├── pyproject.toml                 # Paket yapılandırması
└── requirements.txt               # Python bağımlılıkları
```

---

## Kurulum ve Çalıştırma

### 1. Bağımlılıkları Yükleyin

```bash
pip install -r requirements.txt
```

### 2. Standart Karşılaştırma Senaryolarını Çalıştırın

4 farklı senaryoyu (Normal, Uzak Spike + Limiter, Yakın Spike + Limiter, Korumasız Spike) koşturur, konsol raporunu basar ve `assets/radar_spike_analysis.png` grafiğini üretir:

```bash
python main.py
```

### 3. Özel Parametrelerle Tekli Senaryo Çalıştırın

```bash
# 80V spike, 5.8 km menzilde, PIN limiter kapalı:
python main.py --spike-v 80 --spike-km 5.8 --no-limiter --output ozel_senaryo.png
```

### 4. Etkileşimli Web Simülatörü

Herhangi bir sunucu veya ek kütüphane gerekmeden `web/index.html` dosyasını tarayıcınızda doğrudan açabilir ya da GitHub deponuzda **Settings → Pages** altından yayınlayabilirsiniz.

### 5. Birim Testlerini Çalıştırın

```bash
python -m unittest discover -s tests -v
```

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
