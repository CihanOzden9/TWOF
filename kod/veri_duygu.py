"""Financial PhraseBank (FPB) hazırlığı.

- Kaynak: yazarların orijinal dosyaları (Sentences_*Agree.txt, "cümle@etiket", cp1252 kodlu).
  Kaggle'daki all-data.csv aynı 4.846 cümleyi aynı sırada içerir; .txt dosyaları ayrıca
  uzlaşı düzeyini (%50 / %66 / %75 / %100) verdiği için onları kullanıyoruz.
- Birebir tekrar eden cümlelerden biri tutulur; etiketleri çelişen cümleler tamamen çıkarılır.
- Tabakalı bölme: %70 eğitim, %15 doğrulama, %15 test (sınıf oranları korunur).
"""
import pandas as pd
from sklearn.model_selection import train_test_split

import ayarlar
from kayit import kaydedici, sayi

log = kaydedici("veri_duygu")

ETIKETLER = ["negative", "neutral", "positive"]
UZLASI_DOSYALARI = {100: "Sentences_AllAgree.txt", 75: "Sentences_75Agree.txt",
                    66: "Sentences_66Agree.txt", 50: "Sentences_50Agree.txt"}


def _oku(dosya_adi: str) -> pd.DataFrame:
    metin = (ayarlar.FPB_KLASORU / dosya_adi).read_text(encoding="cp1252")
    satirlar = [s for s in metin.splitlines() if s.strip()]
    ayrik = [s.rsplit("@", 1) for s in satirlar]
    return pd.DataFrame({"metin": [a[0].strip() for a in ayrik], "etiket": [a[1].strip() for a in ayrik]})


def hazirla() -> dict:
    df = _oku(UZLASI_DOSYALARI[50])
    assert set(df["etiket"]) == set(ETIKETLER), set(df["etiket"])
    ham_sayi = len(df)

    # Uzlaşı düzeyi: cümlenin yer aldığı en sıkı dosya
    df["uzlasi"] = 50
    for duzey in (66, 75, 100):
        kume = set(_oku(UZLASI_DOSYALARI[duzey])["metin"])
        df.loc[df["metin"].isin(kume), "uzlasi"] = duzey

    # Tekrarlar ve çelişkiler
    etiket_sayisi = df.groupby("metin")["etiket"].transform("nunique")
    celiskili = etiket_sayisi > 1
    celiskili_cumle = df.loc[celiskili, "metin"].nunique()
    df = df.loc[~celiskili]
    tekrar = df.duplicated(subset=["metin", "etiket"])
    df = df.loc[~tekrar].reset_index(drop=True)
    log.info("FPB: %s cümle okundu; %s tekrar ve %s çelişkili cümle (%s satır) çıkarıldı → %s cümle",
             sayi(ham_sayi), sayi(tekrar.sum()), sayi(celiskili_cumle), sayi(celiskili.sum()), sayi(len(df)))

    # Tabakalı bölme
    egitim, gecici = train_test_split(df.index, test_size=0.30, stratify=df["etiket"], random_state=ayarlar.TOHUM)
    dogrulama, test = train_test_split(gecici, test_size=0.50, stratify=df.loc[gecici, "etiket"], random_state=ayarlar.TOHUM)
    df["bolum"] = "egitim"
    df.loc[dogrulama, "bolum"] = "dogrulama"
    df.loc[test, "bolum"] = "test"
    df["etiket"] = pd.Categorical(df["etiket"], categories=ETIKETLER)
    df["bolum"] = pd.Categorical(df["bolum"], categories=["egitim", "dogrulama", "test"])

    ayarlar.ARA.mkdir(parents=True, exist_ok=True)
    df.to_parquet(ayarlar.FPB, index=False)

    bolum_tablosu = pd.crosstab(df["bolum"], df["etiket"], margins=True, margins_name="toplam")
    bolum_tablosu.to_csv(ayarlar.TABLO / "fpb_bolumler.csv")
    # Uzlaşı tablosu: orijinal dosyalar gibi kümülatif (>= düzey)
    uzlasi = pd.DataFrame({f">=%{d}" if d < 100 else "%100": df.loc[df["uzlasi"] >= d, "etiket"].value_counts().reindex(ETIKETLER)
                           for d in (50, 66, 75, 100)}).T
    uzlasi.index.name = "uzlasi"
    uzlasi.to_csv(ayarlar.TABLO / "fpb_uzlasi.csv")
    log.info("FPB bölmeleri: %s", {k: int(v) for k, v in df["bolum"].value_counts().sort_index().items()})

    kelime = df["metin"].str.split().str.len()
    return {
        "okunan": ham_sayi,
        "tekrar_cikarilan": int(tekrar.sum()),
        "celiskili_cumle": int(celiskili_cumle),
        "kalan": len(df),
        "etiketler": {k: int(v) for k, v in df["etiket"].value_counts().reindex(ETIKETLER).items()},
        "bolumler": {k: int(v) for k, v in df["bolum"].value_counts().sort_index().items()},
        "kelime_medyan": float(kelime.median()),
    }
