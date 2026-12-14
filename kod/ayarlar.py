"""Proje genelinde kullanılan yollar ve sabitler.

Bütün modüller buradaki değerleri kullanır; bir eşiği değiştirmek için tek yer burasıdır.
"""
from pathlib import Path

# --- Klasörler -------------------------------------------------------------------------
KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "data"
HAM = VERI / "raw"
HAM_HABER = HAM / "news"
HAM_DUYGU = HAM / "sentiment"
HAM_FIYAT = HAM / "prices"
ARA = VERI / "ara"  # temizlenmiş ara çıktılar (.parquet)

CIKTI = KOK / "ciktilar"
GRAFIK = CIKTI / "grafikler"
TABLO = CIKTI / "tablolar"
MODEL = CIKTI / "modeller"
LOG_DOSYASI = CIKTI / "calisma_log.txt"

# --- Ham dosyalar ----------------------------------------------------------------------
HABER_DOSYASI = HAM_HABER / "analyst_ratings_processed.csv"
FPB_KLASORU = HAM_DUYGU / "FinancialPhraseBank"
FIYAT_ZIP = HAM_FIYAT / "stock-market-dataset.zip"

KAGGLE_URL = "https://www.kaggle.com/api/v1/datasets/download/{}"
# ad: (Kaggle kimliği, hedef klasör, zip açılsın mı?)
VERI_SETLERI = {
    "haber": ("miguelaenlle/massive-stock-news-analysis-db-for-nlpbacktests", HAM_HABER, True),
    "duygu": ("ankurzing/sentiment-analysis-for-financial-news", HAM_DUYGU, True),
    "fiyat": ("jacksoncrow/stock-market-dataset", HAM_FIYAT, False),  # zip içinden okunur
}

# --- Ara çıktılar ----------------------------------------------------------------------
HABER_TEMIZ = ARA / "haberler_temiz.parquet"  # temizlik sonrası, olay günü yok
HABERLER = ARA / "haberler.parquet"  # olay günü atanmış, fiyatı olanlar
FPB = ARA / "fpb.parquet"
GETIRILER = ARA / "getiriler.parquet"
HISSE_BILGI = ARA / "hisse_bilgi.parquet"

# --- Zaman ve dönem --------------------------------------------------------------------
SAAT_DILIMI = "America/New_York"
KAPANIS_SAATI = 16  # normal günlerde 16:00
ERKEN_KAPANIS_SAATI = 13  # yarım günlerde 13:00 (bkz. olay_gunu.py)
DONEM_BASLANGIC = "2010-01-01"
DONEM_BITIS = "2020-03-31"
FIYAT_BASLANGIC = "2009-11-01"  # olay penceresinin t-5 günleri için birkaç hafta önce

# --- Temizlik eşikleri -----------------------------------------------------------------
GENEL_BASLIK_ESIGI = 5  # aynı başlık >= 5 farklı hissede geçiyorsa "genel liste" haberi
ASIRI_GETIRI = 0.5  # |günlük getiri| > %50 ise "aşırı" olarak işaretlenir (gerçek olabilir)
SORUNLU_HISSE_ESIGI = 20  # bu kadar ya da daha fazla aşırı günü olan hissenin verisi şüpheli sayılır
PIYASA = "SPY"  # anormal getiri için kıyas

# --- Genel -----------------------------------------------------------------------------
RAM_GB = 12  # süreç (ve alt süreçleri) için üst bellek sınırı
TOHUM = 42
