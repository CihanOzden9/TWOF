"""Projeyi uçtan uca çalıştıran ana betik.

Örnekler:
    .venv\\Scripts\\python kod\\main.py                   # 1. gün adımlarının hepsi
    .venv\\Scripts\\python kod\\main.py --adim fiyat      # tek adım
    .venv\\Scripts\\python kod\\main.py --yeniden         # var olan çıktıları yeniden üret
    .venv\\Scripts\\python kod\\main.py --ram-gb 8        # bellek sınırını değiştir

Her adımın çıktısı diskte varsa adım atlanır; iş yarıda kesilirse aynı komut kaldığı yerden devam eder.
Süreç (ve alt süreçleri) varsayılan olarak en fazla 12 GB RAM kullanabilir.
"""
import argparse
import json
import time

import ayarlar
import bellek
from kayit import kaydedici, sayi

log = kaydedici()


def _adim_indir():
    import indir
    indir.indir()
    return {}


def _adim_haber():
    import veri_haber
    return veri_haber.temizle()


def _adim_duygu_veri():
    import veri_duygu
    return veri_duygu.hazirla()


def _adim_fiyat():
    import pandas as pd
    import fiyat
    haber_sayilari = pd.read_parquet(ayarlar.HABER_TEMIZ, columns=["hisse"])["hisse"].astype(str).value_counts()
    return fiyat.hazirla(haber_sayilari)


def _adim_olay_gunu():
    import olay_gunu
    return olay_gunu.calistir()


def _adim_kesif():
    import gorsellestirme
    return {"grafikler": gorsellestirme.gun1_grafikleri()}


# ad: (fonksiyon, bu adımın ürettiği dosyalar)
ADIMLAR = {
    "indir": (_adim_indir, [ayarlar.HABER_DOSYASI, ayarlar.FPB_KLASORU / "Sentences_50Agree.txt", ayarlar.FIYAT_ZIP]),
    "haber": (_adim_haber, [ayarlar.HABER_TEMIZ, ayarlar.TABLO / "yillik_haber.csv"]),
    "duygu_veri": (_adim_duygu_veri, [ayarlar.FPB, ayarlar.TABLO / "fpb_uzlasi.csv"]),
    "fiyat": (_adim_fiyat, [ayarlar.GETIRILER, ayarlar.HISSE_BILGI]),
    "olay_gunu": (_adim_olay_gunu, [ayarlar.HABERLER, ayarlar.TABLO / "olay_gunu_ornekleri.csv"]),
    "kesif": (_adim_kesif, [ayarlar.GRAFIK / "01_yillik_haber.png", ayarlar.GRAFIK / "06_fpb_uzlasi.png"]),
}
GRUPLAR = {
    "gun1": ["indir", "haber", "duygu_veri", "fiyat", "olay_gunu", "kesif"],
}
GRUPLAR["hepsi"] = list(ADIMLAR)


def _ozetleri_birlestir() -> None:
    ozet = {}
    for adim in ADIMLAR:
        yol = ayarlar.TABLO / f"ozet_{adim}.json"
        if yol.exists():
            ozet[adim] = json.loads(yol.read_text(encoding="utf-8"))
    (ayarlar.CIKTI / "veri_ozeti.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Finansal haber duygusu ve hisse getirileri projesi")
    ap.add_argument("--adim", nargs="+", default=["gun1"], choices=list(ADIMLAR) + list(GRUPLAR),
                    help="çalıştırılacak adım(lar) ya da grup (varsayılan: gun1)")
    ap.add_argument("--yeniden", action="store_true", help="çıktısı olan adımları da yeniden çalıştır")
    ap.add_argument("--ram-gb", type=float, default=ayarlar.RAM_GB, help="bellek üst sınırı (GB)")
    args = ap.parse_args()

    bellek.sinirla(args.ram_gb)
    for klasor in (ayarlar.ARA, ayarlar.TABLO, ayarlar.GRAFIK):
        klasor.mkdir(parents=True, exist_ok=True)

    secilen = []
    for ad in args.adim:
        for adim in GRUPLAR.get(ad, [ad]):
            if adim not in secilen:
                secilen.append(adim)
    log.info("=== Çalıştırma başladı: %s (bellek sınırı %s GB) ===", ", ".join(secilen), sayi(args.ram_gb, 1))

    for adim in secilen:
        fonksiyon, ciktilar = ADIMLAR[adim]
        if not args.yeniden and all(c.exists() for c in ciktilar):
            log.info("[%s] çıktıları mevcut, atlandı (yeniden üretmek için --yeniden)", adim)
            continue
        log.info("[%s] başladı", adim)
        bas = time.perf_counter()
        ozet = fonksiyon() or {}
        sure = time.perf_counter() - bas
        ozet["_sure_sn"] = round(sure, 1)
        if ozet:
            (ayarlar.TABLO / f"ozet_{adim}.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2, default=str),
                                                           encoding="utf-8")
        tepe = bellek.tepe_kullanim_gb()
        log.info("[%s] bitti: %s sn, tepe bellek %s GB", adim, sayi(sure, 1), sayi(tepe, 2) if tepe else "?")

    _ozetleri_birlestir()
    log.info("=== Çalıştırma bitti ===")


if __name__ == "__main__":
    main()
