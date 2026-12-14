"""Üç Kaggle veri setini indirir. Kaggle hesabı gerekmez (herkese açık indirme bağlantısı).

- haber ve duygu setleri zip'ten açılır ve zip silinir,
- fiyat seti zip olarak kalır; fiyat.py gerekli dosyaları doğrudan zip'in içinden okur.
"""
import shutil
import urllib.request
import zipfile
from pathlib import Path

import ayarlar
from kayit import kaydedici, sayi

log = kaydedici("indir")

# Var olduğunda indirmeyi atlamak için her setin "hazır" sayıldığı dosya
_HAZIR_ISARETI = {
    "haber": ayarlar.HABER_DOSYASI,
    "duygu": ayarlar.FPB_KLASORU / "Sentences_50Agree.txt",
    "fiyat": ayarlar.FIYAT_ZIP,
}


def _indir(url: str, hedef: Path) -> None:
    gecici = hedef.with_suffix(hedef.suffix + ".part")
    with urllib.request.urlopen(url, timeout=60) as yanit, open(gecici, "wb") as dosya:
        toplam = int(yanit.headers.get("Content-Length", 0))
        inen = 0
        sonraki_rapor = 0.0
        while parca := yanit.read(1 << 20):
            dosya.write(parca)
            inen += len(parca)
            if toplam and inen / toplam >= sonraki_rapor:
                log.info("  %s: %%%d (%s MB)", hedef.name, round(100 * inen / toplam), sayi(inen / 1e6))
                sonraki_rapor += 0.25
    gecici.replace(hedef)


def _guvenli_ac(zip_yolu: Path, klasor: Path) -> None:
    kok = klasor.resolve()
    with zipfile.ZipFile(zip_yolu) as zf:
        for ad in zf.namelist():
            hedef = (klasor / ad).resolve()
            if kok not in hedef.parents and hedef != kok:
                raise ValueError(f"Zip içinde klasör dışına çıkan yol: {ad}")
        zf.extractall(klasor)


def indir(yeniden: bool = False) -> None:
    for ad, (kimlik, klasor, ac) in ayarlar.VERI_SETLERI.items():
        isaret = _HAZIR_ISARETI[ad]
        if isaret.exists() and not yeniden:
            log.info("%s seti zaten var: %s", ad, isaret.relative_to(ayarlar.KOK))
            continue
        klasor.mkdir(parents=True, exist_ok=True)
        url = ayarlar.KAGGLE_URL.format(kimlik)
        log.info("%s seti indiriliyor: %s", ad, kimlik)
        if ac:
            zip_yolu = klasor / "archive.zip"
            _indir(url, zip_yolu)
            _guvenli_ac(zip_yolu, klasor)
            zip_yolu.unlink()
        else:
            _indir(url, ayarlar.FIYAT_ZIP)
        log.info("%s seti hazır.", ad)
    bos = shutil.disk_usage(ayarlar.KOK).free / 1e9
    log.info("Diskte kalan boş alan: %s GB", sayi(bos, 1))


if __name__ == "__main__":
    indir()
