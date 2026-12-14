"""Haber veri setinin okunması ve temizlenmesi.

Adımlar (her birinin satır sayısı veri hunisine yazılır):
1. Ham dosyayı oku; başlığında satır sonu olduğu için ikiye bölünmüş kayıtları onar.
2. Saatleri New York saatine çevir.
3. Dönem filtresi (2010-01-01 .. 2020-03-31, New York tarihi).
4. Genel liste başlıklarını çıkar: aynı başlık >= 5 farklı hissede geçiyorsa, liste kalıbına uyuyorsa
   ya da başlıktaki parantezli kod listesinin ilk hissesi bu satırın hissesi değilse (ikincil anma).
5. Birebir tekrarları çıkar (aynı başlık + aynı dakika + aynı hisse).
Ayrıca her başlığa bir "haber türü" ve "ters nedensellik" işareti eklenir.
"""
import csv
import re

import pandas as pd

import ayarlar
from kayit import kaydedici, sayi

log = kaydedici("veri_haber")

# Fiyat hareketini anlatan (etkilemeyen) başlık kalıpları, ör.
# "Agilent Technologies shares are trading higher after the company reported ..."
TERS_NEDENSELLIK = re.compile(
    r"\b(?:shares|stock)\s+(?:are|is)\s+(?:trading|moving)\s+(?:higher|lower|up|down)\b"
    r"|\b(?:shares|stock)\s+(?:are|is)\s+(?:up|down)\s+[\d.]+\s*%",
    re.IGNORECASE,
)

# Başlığında tarih ya da gün adı geçtiği için ">= 5 hisse" eşiğine takılmayan liste haberleri,
# ör. "Earnings Scheduled For May 13", "6 Industrial Stocks Moving In Friday's Pre-Market Session".
# Tek hisseli biçimler bilerek dışarıda: "Time Warner Cable Hits 52-Week Low of $59.45" kalır.
GENEL_KALIP = re.compile(
    r"^Earnings Scheduled For|Stocks Moving In\b|\bStocks (?:That )?(?:Hit|Hitting|Crossed|Made New|Setting New) (?:New )?52-Week"
    r"|52-Week (?:Highs|Lows) (?:Today|Include|\()|Biggest Movers|Mid-Day (?:Gainers|Losers|Movers)"
    r"|(?:Pre-Market|After[- ]Hours) (?:Movers|Gainers|Losers|Decliners)|(?:Morning|Afternoon|Mid-Day) Market (?:Movers|Losers|Gainers|Update)"
    r"|\bTop (?:Upgrades|Downgrades|Initiations)|Price Target Changes For|Week Ahead|Economic Calendar"
    r"|^Benzinga['’]s (?:Top|Volume|After[- ]Hours|Pre-Market|ETF|Political|Weekly|Daily)"
    r"|^Top \d+ .*Stocks|\bETF (?:Gainers|Decliners|Losers|Movers)",
    re.IGNORECASE,
)
# Başlık sonunda parantez içinde hisse kodu listesi: "AstraZeneca to Acquire Pearl (AZN, GSK, NVS)".
# Haber listedeki ilk hisseye aittir; diğer hisselere yazılmış kopyaları "ikincil anma" sayılır.
HISSE_LISTESI = re.compile(r"\(((?:[A-Z][A-Z.]{0,5},\s*)+[A-Z][A-Z.]{0,5})\)")


def ikincil_anma(basliklar: pd.Series, hisseler: pd.Series) -> pd.Series:
    """Başlıktaki parantezli kod listesinin ilk hissesi bu satırın hissesi değilse True."""
    liste = basliklar.str.extract(HISSE_LISTESI, expand=False)
    ilk = liste.str.split(",").str[0].str.strip()
    return (liste.notna() & (ilk != hisseler.astype(str))).fillna(False).astype(bool)

# Sıra önemli: ilk eşleşen tür atanır.
HABER_TURLERI = [
    ("not_dusurme", re.compile(r"\bdowngrade", re.IGNORECASE)),
    ("not_yukseltme", re.compile(r"\bupgrade", re.IGNORECASE)),
    ("kapsam_baslatma", re.compile(r"\binitiat(?:es|ed|ing)\b", re.IGNORECASE)),
    ("hedef_fiyat", re.compile(r"price target|\bPT\b|\bmaintains\b|\breiterates\b", re.IGNORECASE)),
    ("bilanco", re.compile(r"\bEPS\b|\bearnings\b|\brevenue\b|\bsales\b.*\best(?:imate)?\b|\bguidance\b", re.IGNORECASE)),
]


def ham_oku(yol=ayarlar.HABER_DOSYASI) -> tuple[pd.DataFrame, dict]:
    """CSV'yi satır satır okur; eksik alanlı satırı bir sonrakiyle birleştirerek onarır."""
    kimlik, baslik, zaman, hisse = [], [], [], []
    onarilan = atilan = 0
    with open(yol, encoding="utf-8", newline="") as f:
        okuyucu = csv.reader(f)
        basliklar = next(okuyucu)
        assert basliklar[1:] == ["title", "date", "stock"], basliklar
        bekleyen = None
        for satir in okuyucu:
            if bekleyen is not None:
                satir = bekleyen[:-1] + [bekleyen[-1] + " " + satir[0]] + satir[1:]
            if len(satir) < 4:
                bekleyen = satir
                continue
            if len(satir) > 4:
                atilan += 1
                bekleyen = None
                continue
            if bekleyen is not None:
                onarilan += 1
                bekleyen = None
            kimlik.append(satir[0])
            baslik.append(satir[1])
            zaman.append(satir[2])
            hisse.append(satir[3])
        if bekleyen is not None:
            atilan += 1
    df = pd.DataFrame({"kimlik": kimlik, "baslik": baslik, "zaman_ham": zaman, "hisse": hisse})
    return df, {"onarilan_kayit": onarilan, "atilan_kayit": atilan}


def haber_turu(basliklar: pd.Series) -> pd.Series:
    tur = pd.Series("diger", index=basliklar.index, dtype="object")
    atanmamis = pd.Series(True, index=basliklar.index)
    for ad, kalip in HABER_TURLERI:
        eslesen = atanmamis & basliklar.str.contains(kalip)
        tur[eslesen] = ad
        atanmamis &= ~eslesen
    return tur.astype("category")


def temizle() -> dict:
    """Ham haber dosyasını temizler, HABER_TEMIZ'e yazar ve özet istatistikleri döndürür."""
    df, onarim = ham_oku()
    log.info("Ham dosya okundu: %s kayıt (%s kayıt onarıldı, %s atıldı)",
             sayi(len(df)), sayi(onarim["onarilan_kayit"]), sayi(onarim["atilan_kayit"]))

    df["baslik"] = df["baslik"].str.strip()
    df["hisse"] = df["hisse"].str.strip().str.upper()
    df["zaman"] = pd.to_datetime(df["zaman_ham"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ayarlar.SAAT_DILIMI)
    gecersiz = df["zaman"].isna() | (df["baslik"] == "") | (df["hisse"] == "")
    if gecersiz.any():
        log.info("Tarihi/başlığı/hissesi boş %s kayıt çıkarıldı", sayi(gecersiz.sum()))
    df = df.loc[~gecersiz].drop(columns="zaman_ham").reset_index(drop=True)
    df["kimlik"] = pd.to_numeric(df["kimlik"], errors="coerce").astype("Int64")

    huni = [("Geçerli kayıtlar (onarılmış)", len(df), "Kırık satırlar birleştirildi")]
    yillik_ham = df["zaman"].dt.year.value_counts().sort_index()

    # Bir başlığın kaç farklı hisseye yazıldığı, dönem filtresinden önce bütün veri üzerinden sayılır.
    df["_hisse_sayisi"] = df.groupby(df["baslik"].str.lower())["hisse"].transform("nunique")

    # 1) Dönem filtresi (New York tarihi)
    tarih = df["zaman"].dt.tz_localize(None).dt.normalize()
    df = df.loc[(tarih >= ayarlar.DONEM_BASLANGIC) & (tarih <= ayarlar.DONEM_BITIS)].reset_index(drop=True)
    huni.append((f"Dönem: {ayarlar.DONEM_BASLANGIC} → {ayarlar.DONEM_BITIS}", len(df), "Fiyat seti Nisan 2020'de bitiyor"))

    # 2) Genel liste başlıkları
    esik = df["_hisse_sayisi"] >= ayarlar.GENEL_BASLIK_ESIGI
    kalip = df["baslik"].str.contains(GENEL_KALIP) & ~esik
    ikincil = ikincil_anma(df["baslik"], df["hisse"]) & ~esik & ~kalip
    genel = esik | kalip | ikincil
    genel_ornekler = (df.loc[esik, "baslik"].value_counts().head(15).rename_axis("baslik").reset_index(name="satir"))
    kalip_ornekler = pd.concat([
        df.loc[kalip, ["baslik", "hisse"]].drop_duplicates("baslik").sample(15, random_state=ayarlar.TOHUM).assign(kural="liste kalıbı"),
        df.loc[ikincil, ["baslik", "hisse"]].sample(15, random_state=ayarlar.TOHUM).assign(kural="ikincil anma"),
    ])
    genel_kurallar = {"esik": int(esik.sum()), "liste_kalibi": int(kalip.sum()), "ikincil_anma": int(ikincil.sum())}
    df = df.loc[~genel].drop(columns="_hisse_sayisi").reset_index(drop=True)
    huni.append(("Genel liste başlıkları çıkarıldı", len(df),
                 f"≥ {ayarlar.GENEL_BASLIK_ESIGI} hissede geçen ({sayi(genel_kurallar['esik'])}), liste kalıbı "
                 f"({sayi(genel_kurallar['liste_kalibi'])}), ikincil anma ({sayi(genel_kurallar['ikincil_anma'])})"))

    # 3) Birebir tekrarlar
    tekrar = df.assign(_a=df["baslik"].str.lower(), _d=df["zaman"].dt.floor("min")).duplicated(subset=["_a", "_d", "hisse"])
    df = df.loc[~tekrar].reset_index(drop=True)
    huni.append(("Birebir tekrarlar çıkarıldı", len(df), "Aynı başlık + aynı dakika + aynı hisse"))

    # İşaretler
    df["haber_turu"] = haber_turu(df["baslik"])
    df["ters_nedensellik"] = df["baslik"].str.contains(TERS_NEDENSELLIK)
    df["hisse"] = df["hisse"].astype("category")

    ayarlar.ARA.mkdir(parents=True, exist_ok=True)
    df.to_parquet(ayarlar.HABER_TEMIZ, index=False)
    log.info("Temiz haberler yazıldı: %s satır, %s hisse → %s", sayi(len(df)), sayi(df["hisse"].nunique()),
             ayarlar.HABER_TEMIZ.relative_to(ayarlar.KOK))

    ayarlar.TABLO.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(huni, columns=["adim", "satir", "aciklama"]).to_csv(ayarlar.TABLO / "veri_hunisi.csv", index=False)
    genel_ornekler.to_csv(ayarlar.TABLO / "genel_baslik_ornekleri.csv", index=False)
    kalip_ornekler.to_csv(ayarlar.TABLO / "genel_kalip_ornekleri.csv", index=False)
    yillik = pd.DataFrame({"ham": yillik_ham, "temiz": df["zaman"].dt.year.value_counts().sort_index()}).fillna(0).astype(int)
    yillik.rename_axis("yil").to_csv(ayarlar.TABLO / "yillik_haber.csv")
    turler = df["haber_turu"].value_counts().rename_axis("haber_turu").reset_index(name="satir")
    turler.to_csv(ayarlar.TABLO / "haber_turleri.csv", index=False)

    return {
        **onarim,
        "huni": huni,
        "genel_kurallar": genel_kurallar,
        "ters_nedensellik": int(df["ters_nedensellik"].sum()),
        "haber_turleri": dict(zip(turler["haber_turu"], turler["satir"])),
    }
