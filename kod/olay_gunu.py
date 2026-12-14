"""Her habere bir "olay günü" (t) atar ve haberleri fiyat verisiyle eşler.

Kural (New York saati):
- Haber bir işlem gününde kapanıştan ÖNCE yayımlandıysa      → olay günü o gün.
- Kapanışta/SONRA, hafta sonu ya da borsa tatilinde çıktıysa → bir sonraki işlem günü.
Kapanış normalde 16:00; yarım günlerde 13:00. 2010–2020 arasında yarım günler: Şükran Günü'nün
ertesi Cuma, 24 Aralık ve 3 Temmuz (o gün işlem günüyse). Böylece t kapanış fiyatı, t'ye yazılan
bütün haberleri "görmüş" olur ve t+1 getirisi geleceği kullanmadan tahmin edilebilir.
"""
import numpy as np
import pandas as pd

import ayarlar
from kayit import kaydedici, sayi

log = kaydedici("olay_gunu")


def erken_kapanis_gunleri(takvim: pd.DatetimeIndex) -> pd.DatetimeIndex:
    adaylar = []
    for yil in sorted(set(takvim.year)):
        kasim = pd.date_range(f"{yil}-11-01", f"{yil}-11-30")
        sukran = kasim[kasim.day_of_week == 3][3]  # Kasım'ın 4. Perşembesi
        adaylar += [sukran + pd.Timedelta(days=1), pd.Timestamp(f"{yil}-12-24"), pd.Timestamp(f"{yil}-07-03")]
    return pd.DatetimeIndex(adaylar).intersection(takvim)


def olay_gunu_ata(zaman: pd.Series, takvim: pd.DatetimeIndex) -> pd.Series:
    """zaman: saat dilimli yayın zamanları; takvim: sıralı işlem günleri (saat dilimsiz, gece yarısı)."""
    yerel = zaman.dt.tz_convert(ayarlar.SAAT_DILIMI)
    gun = yerel.dt.tz_localize(None).dt.normalize()
    saat = yerel.dt.hour + yerel.dt.minute / 60
    erken = gun.isin(erken_kapanis_gunleri(takvim))
    kapanis = np.where(erken, ayarlar.ERKEN_KAPANIS_SAATI, ayarlar.KAPANIS_SAATI)
    kapanistan_sonra = (saat >= kapanis).to_numpy()

    gunler = takvim.to_numpy().astype("datetime64[ns]")
    g = gun.to_numpy().astype("datetime64[ns]")
    sira = np.where(kapanistan_sonra, np.searchsorted(gunler, g, side="right"), np.searchsorted(gunler, g, side="left"))
    sonuc = np.full(len(g), np.datetime64("NaT", "ns"), dtype="datetime64[ns]")
    icinde = sira < len(gunler)
    sonuc[icinde] = gunler[sira[icinde]]
    return pd.Series(sonuc, index=zaman.index, name="olay_gunu")


def durum(zaman: pd.Series, takvim: pd.DatetimeIndex) -> pd.Series:
    """Raporda göstermek için yayın anının türü (açılış öncesi, seans, kapanış sonrası, tatil...)."""
    yerel = zaman.dt.tz_convert(ayarlar.SAAT_DILIMI)
    gun = yerel.dt.tz_localize(None).dt.normalize()
    dakika = yerel.dt.hour * 60 + yerel.dt.minute
    erken = gun.isin(erken_kapanis_gunleri(takvim))
    kapanis = np.where(erken, ayarlar.ERKEN_KAPANIS_SAATI, ayarlar.KAPANIS_SAATI) * 60
    sonuc = np.select(
        [gun.dt.day_of_week >= 5, ~gun.isin(takvim), dakika < 9 * 60 + 30, dakika < kapanis, erken],
        ["hafta sonu", "borsa tatili", "açılış öncesi", "seans içi", "yarım gün, 13:00 sonrası"],
        default="kapanış sonrası",
    )
    return pd.Series(sonuc, index=zaman.index)


def _ornek_tablo(haber: pd.DataFrame, takvim: pd.DatetimeIndex) -> pd.DataFrame:
    """Şükran Günü haftası 2019'dan her durum için ilk gerçek haber (tatil, yarım gün, hafta sonu dahil)."""
    yerel = haber["zaman"].dt.tz_convert(ayarlar.SAAT_DILIMI)
    hafta = haber.loc[(yerel >= "2019-11-27") & (yerel < "2019-12-02")].sort_values("zaman").copy()
    hafta["durum"] = durum(hafta["zaman"], takvim)
    ornek = hafta.groupby("durum", sort=False).head(1)
    return pd.DataFrame({
        "yayin_ny": ornek["zaman"].dt.tz_convert(ayarlar.SAAT_DILIMI).dt.strftime("%Y-%m-%d %a %H:%M"),
        "durum": ornek["durum"],
        "olay_gunu": ornek["olay_gunu"].dt.strftime("%Y-%m-%d %a"),
        "hisse": ornek["hisse"].astype(str),
        "baslik": ornek["baslik"],
    })


def calistir() -> dict:
    haber = pd.read_parquet(ayarlar.HABER_TEMIZ)
    getiri = pd.read_parquet(ayarlar.GETIRILER, columns=["hisse", "tarih", "r"])
    takvim = pd.DatetimeIndex(np.sort(getiri.loc[getiri["hisse"] == ayarlar.PIYASA, "tarih"].unique()))

    haber["olay_gunu"] = olay_gunu_ata(haber["zaman"], takvim)
    yerel_gun = haber["zaman"].dt.tz_localize(None).dt.normalize()
    ertesi_gune = int((haber["olay_gunu"] > yerel_gun).sum())

    fiyatli = haber["hisse"].astype(str).isin(set(getiri["hisse"].astype(str)))
    haber = haber.loc[fiyatli].reset_index(drop=True)
    haber["hisse"] = haber["hisse"].astype(str).astype("category")

    anahtar = getiri.assign(hisse=getiri["hisse"].astype(str)).rename(columns={"tarih": "olay_gunu"})
    eslesme = haber[["hisse", "olay_gunu"]].astype({"hisse": str}).merge(anahtar, on=["hisse", "olay_gunu"], how="left")
    haber["olay_getirisi_var"] = eslesme["r"].notna().to_numpy()
    haber.to_parquet(ayarlar.HABERLER, index=False)

    # Veri hunisine son adımlar
    huni = pd.read_csv(ayarlar.TABLO / "veri_hunisi.csv")
    huni = huni.loc[~huni["adim"].isin(["Fiyatı bulunan hisseler", "Fiyat verisi olan hisselerin haberleri",
                                        "Olay gününde getirisi olan"])]
    ciftler = haber.loc[haber["olay_getirisi_var"]].groupby(["hisse", "olay_gunu"], observed=True).ngroups
    ek = pd.DataFrame([
        ("Fiyat verisi olan hisselerin haberleri", len(haber),
         f"{sayi(haber['hisse'].nunique())} hisse · {sayi(haber['baslik'].nunique())} tekil başlık"),
        ("Olay gününde getirisi olan", int(haber["olay_getirisi_var"].sum()),
         f"≈{sayi(ciftler)} (hisse, olay günü) çifti"),
    ], columns=huni.columns)
    pd.concat([huni, ek], ignore_index=True).to_csv(ayarlar.TABLO / "veri_hunisi.csv", index=False)

    # Gerçek örnekler (rapor için) ve yayın durumlarının dağılımı
    _ornek_tablo(haber, takvim).to_csv(ayarlar.TABLO / "olay_gunu_ornekleri.csv", index=False)
    durumlar = durum(haber["zaman"], takvim).value_counts(normalize=True)

    ozet = {
        "yayin_durumu_oranlari": {k: round(float(v), 4) for k, v in durumlar.items()},
        "ertesi_gune_kayan_oran": ertesi_gune / len(yerel_gun),
        "fiyatli_satir": len(haber),
        "fiyatli_hisse": int(haber["hisse"].nunique()),
        "tekil_baslik": int(haber["baslik"].nunique()),
        "olay_getirisi_olan": int(haber["olay_getirisi_var"].sum()),
        "hisse_gun_cifti": int(ciftler),
        "erken_kapanis_gunu": len(erken_kapanis_gunleri(takvim)),
    }
    log.info("Olay günü atandı: haberlerin %%%s'i ertesi işlem gününe kaydı; fiyatı olan %s satır, "
             "olay gününde getirisi olan %s satır (%s hisse-gün çifti)",
             sayi(100 * ozet["ertesi_gune_kayan_oran"], 1), sayi(len(haber)), sayi(ozet["olay_getirisi_olan"]), sayi(ciftler))
    return ozet
