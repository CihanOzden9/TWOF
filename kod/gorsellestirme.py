"""Rapor grafikleri. Her fonksiyon ciktilar/ altındaki tablolardan ya da parquet dosyalarından çizer.

Renkler (dataviz referans paleti): tek seri için mavi, önce/sonra karşılaştırması için aynı
mavinin açık ve koyu tonu, olumsuz/nötr/olumlu için kırmızı-gri-mavi ıraksak palet.
Metinler her zaman metin rengindedir; seri rengi taşımaz.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

import ayarlar  # noqa: E402
from kayit import kaydedici, sayi  # noqa: E402

log = kaydedici("gorsellestirme")

METIN = "#191919"
IKINCIL = "#666666"
IZGARA = "#e6e6e6"
MAVI = "#257de0"
MAVI_ACIK = "#84b9f3"
MAVI_KOYU = "#1b64be"
KIRMIZI = "#ec4647"
NOTR_GRI = "#c4c4c4"
SEANS_ZEMINI = "#eef3fa"

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"],
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "semibold",
    "axes.titlelocation": "left",
    "axes.labelcolor": IKINCIL,
    "axes.edgecolor": "#bdbdbd",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": IZGARA,
    "grid.linewidth": 0.8,
    "xtick.color": IKINCIL,
    "ytick.color": IKINCIL,
    "text.color": METIN,
    "legend.frameon": False,
    "figure.dpi": 100,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
})

TUR_ADLARI = {
    "hedef_fiyat": "Hedef fiyat / not koruma",
    "bilanco": "Bilanço (EPS, satış)",
    "not_yukseltme": "Not yükseltme (upgrade)",
    "not_dusurme": "Not düşürme (downgrade)",
    "kapsam_baslatma": "Kapsam başlatma",
    "diger": "Diğer",
}


def _bin(x, _):
    if x >= 1e6:
        return sayi(x / 1e6, 1).rstrip("0").rstrip(",") + " milyon"
    return sayi(x / 1000) + " bin" if x else "0"


def _kaydet(fig, ad: str) -> str:
    ayarlar.GRAFIK.mkdir(parents=True, exist_ok=True)
    yol = ayarlar.GRAFIK / ad
    fig.savefig(yol, facecolor="white")
    plt.close(fig)
    return ad


def yillik_haber() -> str:
    t = pd.read_csv(ayarlar.TABLO / "yillik_haber.csv").set_index("yil")
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    x = np.arange(len(t))
    ax.bar(x - 0.19, t["ham"], width=0.36, color=MAVI_ACIK, label="Ham (geçerli kayıtlar)")
    ax.bar(x + 0.19, t["temiz"], width=0.36, color=MAVI_KOYU, label="Temizlenmiş")
    ax.set_xticks(x, t.index.astype(str))
    ax.yaxis.set_major_formatter(FuncFormatter(_bin))
    ax.grid(axis="x", visible=False)
    ax.set_title("Yıllara göre haber sayısı: temizlik öncesi ve sonrası")
    ax.set_ylabel("Haber satırı")
    ax.legend(loc="upper left", ncols=2)
    ax.text(0, -0.2, "Temizlik: dönem filtresi (2010-01 → 2020-03), genel liste başlıkları ve birebir tekrarlar.",
            transform=ax.transAxes, color=IKINCIL, fontsize=8.5)
    return _kaydet(fig, "01_yillik_haber.png")


def veri_hunisi() -> str:
    t = pd.read_csv(ayarlar.TABLO / "veri_hunisi.csv")
    fig, ax = plt.subplots(figsize=(8.5, 0.55 * len(t) + 1.0))
    y = np.arange(len(t))[::-1]
    ax.barh(y, t["satir"], height=0.55, color=MAVI)
    for yi, deger in zip(y, t["satir"]):
        ax.text(deger + t["satir"].max() * 0.01, yi, sayi(deger), va="center", fontsize=9, color=METIN)
    ax.set_yticks(y, t["adim"])
    ax.xaxis.set_major_formatter(FuncFormatter(_bin))
    ax.set_xlim(0, t["satir"].max() * 1.15)
    ax.grid(axis="y", visible=False)
    ax.set_title("Veri hunisi: her temizlik adımından sonra kalan haber satırı")
    return _kaydet(fig, "02_veri_hunisi.png")


def yayin_saati() -> str:
    haber = pd.read_parquet(ayarlar.HABERLER, columns=["zaman"])
    yerel = haber["zaman"].dt.tz_convert(ayarlar.SAAT_DILIMI)
    dakika = yerel.dt.hour * 60 + yerel.dt.minute
    saat = yerel.dt.hour.value_counts().reindex(range(24), fill_value=0)
    on = (dakika < 9 * 60 + 30).mean()
    seans = ((dakika >= 9 * 60 + 30) & (dakika < 16 * 60)).mean()
    sonra = (dakika >= 16 * 60).mean()

    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    ax.axvspan(9.5, 16, color=SEANS_ZEMINI, zorder=0)
    ax.bar(saat.index + 0.5, saat.values, width=0.8, color=MAVI, zorder=2)
    tepe = saat.max()
    for merkez, metin in [(4.75, f"Açılış öncesi\n%{sayi(100 * on, 1)}"), (12.75, f"Seans (09:30–16:00)\n%{sayi(100 * seans, 1)}"),
                          (20, f"Kapanış sonrası\n%{sayi(100 * sonra, 1)}")]:
        ax.text(merkez, tepe * 1.07, metin, ha="center", va="bottom", fontsize=9, color=METIN)
    ax.set_ylim(0, tepe * 1.32)
    ax.set_xlim(0, 24)
    ax.set_xticks(range(0, 25, 2), [f"{h:02d}:00" for h in range(0, 25, 2)])
    ax.yaxis.set_major_formatter(FuncFormatter(_bin))
    ax.grid(axis="x", visible=False)
    ax.set_title("Haberlerin yayın saati (New York saati)")
    ax.set_xlabel("Saat")
    ax.set_ylabel("Haber satırı")
    return _kaydet(fig, "03_yayin_saati.png")


def hisse_basina_haber() -> str:
    haber = pd.read_parquet(ayarlar.HABERLER, columns=["hisse"])
    adet = haber["hisse"].value_counts()
    adet = adet[adet > 0]
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    kutular = np.logspace(0, np.log10(adet.max() * 1.05), 40)
    sayilar, _, _ = ax.hist(adet, bins=kutular, color=MAVI, edgecolor="white", linewidth=0.8)
    ax.set_xscale("log")
    tepe = sayilar.max() * 1.18
    ax.set_ylim(0, tepe)
    medyan = adet.median()
    ax.axvline(medyan, color=METIN, linewidth=1, linestyle="--")
    ax.text(medyan * 1.08, tepe * 0.95, f"medyan: {sayi(medyan)} haber", fontsize=9, color=METIN, va="top")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: sayi(v)))
    ax.grid(axis="x", visible=False)
    ax.set_title(f"Hisse başına haber sayısı ({sayi(len(adet))} hisse, log ölçek)")
    ax.set_xlabel("Bir hissenin toplam haber sayısı")
    ax.set_ylabel("Hisse sayısı")
    return _kaydet(fig, "04_hisse_basina_haber.png")


def haber_turleri() -> str:
    haber = pd.read_parquet(ayarlar.HABERLER, columns=["haber_turu"])
    t = haber["haber_turu"].value_counts()
    t = t.rename(index=TUR_ADLARI).sort_values()
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    ax.barh(t.index, t.values, height=0.55, color=MAVI)
    for i, deger in enumerate(t.values):
        ax.text(deger + t.max() * 0.01, i, f"{sayi(deger)}  (%{sayi(100 * deger / t.sum(), 1)})", va="center", fontsize=9)
    ax.set_xlim(0, t.max() * 1.22)
    ax.xaxis.set_major_formatter(FuncFormatter(_bin))
    ax.grid(axis="y", visible=False)
    ax.set_title("Haber türleri (başlıktaki anahtar kelimelere göre)")
    return _kaydet(fig, "05_haber_turleri.png")


def fpb_uzlasi() -> str:
    t = pd.read_csv(ayarlar.TABLO / "fpb_uzlasi.csv").set_index("uzlasi")
    etiketler = [("negative", "Olumsuz", KIRMIZI), ("neutral", "Nötr", NOTR_GRI), ("positive", "Olumlu", MAVI)]
    oran = t.div(t.sum(axis=1), axis=0)
    adlar = {">=%50": "≥ %50 uzlaşı (tümü)", ">=%66": "≥ %66 uzlaşı", ">=%75": "≥ %75 uzlaşı", "%100": "%100 uzlaşı"}
    fig, ax = plt.subplots(figsize=(8.5, 3.0))
    y = np.arange(len(t))[::-1]
    sol = np.zeros(len(t))
    for anahtar, ad, renk in etiketler:
        ax.barh(y, oran[anahtar], left=sol, height=0.55, color=renk, edgecolor="white", linewidth=1.5, label=ad)
        for yi, s, o in zip(y, sol, oran[anahtar]):
            if o > 0.07:
                ax.text(s + o / 2, yi, f"%{sayi(100 * o)}", ha="center", va="center", fontsize=9,
                        color="white" if renk != NOTR_GRI else METIN)
        sol += oran[anahtar].to_numpy()
    for yi, n in zip(y, t.sum(axis=1)):
        ax.text(1.01, yi, f"n = {sayi(n)}", va="center", fontsize=9, color=IKINCIL)
    ax.set_yticks(y, [adlar.get(i, i) for i in t.index])
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"%{int(v * 100)}"))
    ax.grid(False)
    ax.set_title("Financial PhraseBank: uzlaşı düzeyine göre etiket dağılımı")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.38), ncols=3)
    return _kaydet(fig, "06_fpb_uzlasi.png")


def gun1_grafikleri() -> list[str]:
    adlar = [yillik_haber(), veri_hunisi(), yayin_saati(), hisse_basina_haber(), haber_turleri(), fpb_uzlasi()]
    log.info("%d grafik çizildi: %s", len(adlar), ", ".join(adlar))
    return adlar
