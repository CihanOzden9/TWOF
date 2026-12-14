"""Fiyat verisi: getiri ve anormal getiri hesapları.

Kaynak: Kaggle jacksoncrow/stock-market-dataset (zip açılmadan, içinden okunur).
- İşlem günü takvimi = SPY dosyasındaki tarihler (borsanın açık olduğu günler).
- Her hisse kendi ilk-son tarihi arasında takvime oturtulur; eksik gün NaN kalır, böylece
  getiri hiçbir zaman bir boşluğun üstünden atlayarak hesaplanmaz.
- r(t)  = AdjClose(t) / AdjClose(t-1) - 1   (bölünme ve temettüye göre düzeltilmiş kapanış)
- AR(t) = r_hisse(t) - r_SPY(t)
- "supheli": veri hatası olduğu düşünülen satırlar (geri dönen sıçramalar, çok sayıda aşırı günü olan hisseler).
  Gerçek büyük hareketler (ör. FDA reddi) silinmez; "asiri" (|r| > %50) ayrı bir işarettir.
"""
import zipfile

import numpy as np
import pandas as pd

import ayarlar
from kayit import kaydedici, sayi

log = kaydedici("fiyat")


def _dosya_haritasi(zf: zipfile.ZipFile) -> dict[str, str]:
    harita = {}
    for ad in zf.namelist():
        if ad.endswith(".csv") and ad.count("/") == 1:
            klasor, dosya = ad.split("/")
            sembol = dosya[:-4].upper()
            if klasor == "stocks" or sembol not in harita:  # aynı sembol iki yerdeyse hisseyi tercih et
                harita[sembol] = ad
    return harita


def _oku(zf: zipfile.ZipFile, ad: str) -> pd.DataFrame:
    with zf.open(ad) as f:
        df = pd.read_csv(f, usecols=["Date", "Adj Close", "Volume"])
    df["Date"] = pd.to_datetime(df["Date"]).astype("datetime64[ns]")
    df = df.loc[df["Date"] >= ayarlar.FIYAT_BASLANGIC].drop_duplicates("Date", keep="last")
    return df.loc[df["Adj Close"] > 0].sort_values("Date")


def _hisse_bilgisi(zf: zipfile.ZipFile) -> pd.DataFrame:
    with zf.open("symbols_valid_meta.csv") as f:
        meta = pd.read_csv(f)
    sutunlar = {"Symbol": "hisse", "Security Name": "ad", "Listing Exchange": "borsa", "ETF": "etf"}
    meta = meta[[s for s in sutunlar if s in meta.columns]].rename(columns=sutunlar)
    meta["hisse"] = meta["hisse"].astype(str).str.upper()
    return meta.drop_duplicates("hisse")


def hazirla(haber_sayilari: pd.Series) -> dict:
    """haber_sayilari: hisse -> temiz haber satırı sayısı (hangi hisselerin okunacağını belirler)."""
    istenen = sorted(set(haber_sayilari.index.astype(str)))
    with zipfile.ZipFile(ayarlar.FIYAT_ZIP) as zf:
        harita = _dosya_haritasi(zf)
        spy = _oku(zf, harita[ayarlar.PIYASA])
        takvim = pd.DatetimeIndex(spy["Date"].values)
        r_spy = spy.set_index("Date")["Adj Close"].pct_change()
        log.info("İşlem günü takvimi (SPY): %s gün, %s → %s", sayi(len(takvim)), takvim[0].date(), takvim[-1].date())

        parcalar, bulunamayan, takvim_disi, eksik_gun, bilgi = [], [], 0, {}, []
        for i, hisse in enumerate([ayarlar.PIYASA] + [h for h in istenen if h != ayarlar.PIYASA]):
            ad = harita.get(hisse)
            if ad is None:
                bulunamayan.append(hisse)
                continue
            df = spy if hisse == ayarlar.PIYASA else _oku(zf, ad)
            if df.empty:
                bulunamayan.append(hisse)
                continue
            s = df.set_index("Date")
            takvim_disi += int((~s.index.isin(takvim)).sum())
            gunler = takvim[(takvim >= s.index[0]) & (takvim <= s.index[-1])]
            s = s.reindex(gunler)
            eksik_gun[hisse] = int(s["Adj Close"].isna().sum())
            fiyat = s["Adj Close"].to_numpy()
            r = np.full(len(fiyat), np.nan)
            r[1:] = fiyat[1:] / fiyat[:-1] - 1
            parcalar.append(pd.DataFrame({
                "hisse": hisse,
                "tarih": gunler,
                "adj_close": fiyat,
                "hacim": s["Volume"].to_numpy(dtype="float64"),
                "r": r,
            }))
            bilgi.append((hisse, ad.split("/")[0], gunler[0], gunler[-1], len(gunler), eksik_gun[hisse]))
            if (i + 1) % 1000 == 0:
                log.info("  %s / %s hisse okundu", sayi(i + 1), sayi(len(istenen)))
        meta = _hisse_bilgisi(zf)

    getiri = pd.concat(parcalar, ignore_index=True)
    getiri["hisse"] = getiri["hisse"].astype("category")
    getiri["ar"] = getiri["r"] - r_spy.reindex(getiri["tarih"]).to_numpy()
    getiri["asiri"] = getiri["r"].abs() > ayarlar.ASIRI_GETIRI

    # Veri hataları (gerçek büyük hareketler değil):
    # 1) Sıçrayıp ertesi gün tamamen geri dönen gün: |r| > %50 ve iki günlük toplam getiri ±%5 içinde.
    #    Hem sıçrama günü hem geri dönüş günü şüphelidir.
    # 2) Çok sayıda aşırı günü olan hisse (ör. CCX: iki menkul kıymetin verisi karışmış gibi).
    grup = getiri.groupby("hisse", observed=True)
    r_sonra = grup["r"].shift(-1)
    sicrama = getiri["asiri"] & (((1 + getiri["r"]) * (1 + r_sonra) - 1).abs() < 0.05)
    sicrama_sonrasi = sicrama.groupby(getiri["hisse"], observed=True).shift(1, fill_value=False).astype(bool)
    asiri_gun = grup["asiri"].transform("sum")
    sorunlu_hisse = asiri_gun >= ayarlar.SORUNLU_HISSE_ESIGI
    getiri["supheli"] = sicrama | sicrama_sonrasi | sorunlu_hisse
    sorunlu_liste = sorted(getiri.loc[sorunlu_hisse, "hisse"].astype(str).unique())
    getiri.to_parquet(ayarlar.GETIRILER, index=False)

    bilgi = pd.DataFrame(bilgi, columns=["hisse", "klasor", "ilk_tarih", "son_tarih", "gun", "eksik_gun"])
    bilgi = bilgi.merge(meta, on="hisse", how="left")
    bilgi["haber_satiri"] = bilgi["hisse"].map(haber_sayilari).fillna(0).astype(int)
    bilgi.to_parquet(ayarlar.HISSE_BILGI, index=False)

    kayip = (pd.Series(bulunamayan, name="hisse").to_frame()
             .assign(haber_satiri=lambda d: d["hisse"].map(haber_sayilari).fillna(0).astype(int))
             .sort_values("haber_satiri", ascending=False))
    kayip.to_csv(ayarlar.TABLO / "fiyat_bulunamayan_hisseler.csv", index=False)

    toplam_haber = int(haber_sayilari.sum())
    kapsanan_haber = int(haber_sayilari[haber_sayilari.index.astype(str).isin(set(bilgi["hisse"]))].sum())
    ozet = {
        "takvim_gun": len(takvim),
        "takvim_ilk": str(takvim[0].date()),
        "takvim_son": str(takvim[-1].date()),
        "istenen_hisse": len(istenen),
        "bulunan_hisse": int(len(bilgi) - (ayarlar.PIYASA not in istenen)),
        "bulunamayan_hisse": len(bulunamayan),
        "haber_kapsami": kapsanan_haber / toplam_haber,
        "getiri_satiri": len(getiri),
        "takvim_disi_satir": takvim_disi,
        "eksik_gun_toplam": int(sum(eksik_gun.values())),
        "asiri_getiri_gunu": int(getiri["asiri"].sum()),
        "sicrama_gunu": int(sicrama.sum()),
        "sorunlu_hisseler": sorunlu_liste,
        "supheli_satir": int(getiri["supheli"].sum()),
    }
    log.info("Veri hatası işaretleri: %s sıçrama günü, %s sorunlu hisse (%s), toplam %s şüpheli satır",
             sayi(ozet["sicrama_gunu"]), len(sorunlu_liste), ", ".join(sorunlu_liste[:10]), sayi(ozet["supheli_satir"]))
    log.info("Fiyatlar: %s/%s hisse bulundu (haber satırlarının %%%s'i), %s getiri satırı, %s aşırı (|r|>%%50) gün",
             sayi(ozet["bulunan_hisse"]), sayi(len(istenen)), sayi(100 * ozet["haber_kapsami"], 1),
             sayi(len(getiri)), sayi(ozet["asiri_getiri_gunu"]))
    return ozet
