"""Konsola ve ciktilar/calisma_log.txt dosyasına aynı anda yazan kayıt (log) ayarı."""
import logging
import sys

import ayarlar

_kurulu = False


def kaydedici(ad: str = "proje") -> logging.Logger:
    global _kurulu
    log = logging.getLogger("proje")
    if not _kurulu:
        ayarlar.CIKTI.mkdir(parents=True, exist_ok=True)
        bicim = logging.Formatter("%(asctime)s  %(levelname)-7s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
        dosya = logging.FileHandler(ayarlar.LOG_DOSYASI, encoding="utf-8")
        dosya.setFormatter(bicim)
        konsol = logging.StreamHandler(sys.stdout)
        konsol.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S"))
        log.addHandler(dosya)
        log.addHandler(konsol)
        log.setLevel(logging.INFO)
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        _kurulu = True
    return log if ad == "proje" else log.getChild(ad)


def sayi(n: float, ondalik: int = 0) -> str:
    """Türkçe sayı biçimi: 1.234.567 ve 12,5"""
    metin = f"{n:,.{ondalik}f}"
    return metin.replace(",", "§").replace(".", ",").replace("§", ".")
