"""Olay günü kuralının testleri (kural: kod/olay_gunu.py)."""
import pandas as pd
import pytest

from olay_gunu import durum, erken_kapanis_gunleri, olay_gunu_ata

NY = "America/New_York"


def _takvim(bas: str, son: str, tatiller=()) -> pd.DatetimeIndex:
    return pd.bdate_range(bas, son).drop(pd.DatetimeIndex(list(tatiller)))


def _ata(zamanlar, takvim):
    seri = pd.Series([pd.Timestamp(z, tz=NY) for z in zamanlar])
    return [str(d.date()) for d in olay_gunu_ata(seri, takvim)]


# Proje planı (PDF, Bölüm 5.2) örnekleri; 25 Mayıs 2020 Memorial Day, borsa kapalı.
MAYIS_2020 = _takvim("2020-05-01", "2020-06-30", ["2020-05-25"])


@pytest.mark.parametrize("zaman, beklenen", [
    ("2020-05-21 16:06", "2020-05-22"),  # Agilent bilançosu kapanıştan sonra -> Cuma
    ("2020-05-22 08:37", "2020-05-22"),  # açılış öncesi -> aynı gün
    ("2020-05-22 11:23", "2020-05-22"),  # seans içi -> aynı gün
    ("2020-05-23 17:24", "2020-05-26"),  # Cumartesi -> Salı (Pazartesi tatil)
    ("2020-05-25 07:32", "2020-05-26"),  # tatil günü -> Salı
])
def test_pdf_ornekleri(zaman, beklenen):
    assert _ata([zaman], MAYIS_2020) == [beklenen]


def test_kapanis_siniri():
    # 15:59 aynı günün haberi, tam 16:00 ise ertesi işlem gününün
    assert _ata(["2020-05-21 15:59", "2020-05-21 16:00"], MAYIS_2020) == ["2020-05-21", "2020-05-22"]


def test_cuma_kapanis_sonrasi_pazartesiye_gider():
    assert _ata(["2020-05-29 18:00"], MAYIS_2020) == ["2020-06-01"]


SUKRAN_2019 = _takvim("2019-06-01", "2019-12-31", ["2019-07-04", "2019-09-02", "2019-11-28", "2019-12-25"])


def test_erken_kapanis_gunleri_2019():
    gunler = {str(d.date()) for d in erken_kapanis_gunleri(SUKRAN_2019)}
    assert gunler == {"2019-07-03", "2019-11-29", "2019-12-24"}


def test_yarim_gunde_13_sonrasi_ertesi_gune():
    # 29 Kasım 2019 (Şükran Günü'nün ertesi) borsa 13:00'te kapanır
    assert _ata(["2019-11-29 12:59", "2019-11-29 13:00"], SUKRAN_2019) == ["2019-11-29", "2019-12-02"]


def test_durum_etiketleri():
    zaman = pd.Series([pd.Timestamp(z, tz=NY) for z in [
        "2019-11-27 07:00", "2019-11-27 10:00", "2019-11-27 17:00",
        "2019-11-28 10:00", "2019-11-29 14:00", "2019-11-30 10:00"]])
    assert list(durum(zaman, SUKRAN_2019)) == [
        "açılış öncesi", "seans içi", "kapanış sonrası", "borsa tatili", "yarım gün, 13:00 sonrası", "hafta sonu"]


def test_takvim_disi_nat():
    # Takvimin son gününden sonraki haber için olay günü yoktur
    sonuc = olay_gunu_ata(pd.Series([pd.Timestamp("2020-06-30 17:00", tz=NY)]), MAYIS_2020)
    assert sonuc.isna().all()
