"""Haber okuma/temizlik yardımcılarının testleri (kod/veri_haber.py)."""
import pandas as pd

from veri_haber import GENEL_KALIP, TERS_NEDENSELLIK, haber_turu, ham_oku, ikincil_anma


def test_ikincil_anma():
    baslik = pd.Series(["AstraZeneca to Acquire Pearl Therapeutics (AZN, GSK, NVS)"] * 3 + ["Apple Unveils iPhone"])
    hisse = pd.Series(["AZN", "GSK", "NVS", "AAPL"])
    assert list(ikincil_anma(baslik, hisse)) == [False, True, True, False]


def test_genel_liste_kalibi():
    for liste in ["Earnings Scheduled For May 13 (A, SVA, CADC, TRIT)",
                  "6 Industrial Stocks Moving In Friday's Pre-Market Session",
                  "Stocks That Crossed 52-Week Highs (TDSC, AAON, ACTG, AAME, BBSI)",
                  "Benzinga's ETF Gainers (HHH, EWV, DPK, TZA, ERY)",
                  "Afternoon Market Update (DELL, RSH, SPLS, ODP)",
                  "Benzinga’s Volume Movers"]:
        assert GENEL_KALIP.search(liste), liste
    for tekil in ["Agilent Technologies Q2 Adj. EPS $0.71 Beats $0.61 Estimate",
                  "Apple (AAPL) Unveils New iPhone",
                  "Goldman Sachs Downgrades Apple to Neutral",
                  "Analysts Split On Tesla (Buy, Hold, Sell)",
                  "Time Warner Cable Hits 52-Week Low of $59.45",
                  "Chipotle Shares Up ~3.3% At $419.24 In After-Hours Session"]:
        assert not GENEL_KALIP.search(tekil), tekil


def test_kirik_satir_onarimi(tmp_path):
    # Başlığın içinde tırnaksız satır sonu var: kayıt iki satıra bölünmüş
    icerik = (
        ",title,date,stock\n"
        "0,Normal Baslik,2020-06-05 10:30:00-04:00,A\n"
        "1,Sterne Agee Provides Color on Aaron's\n"
        ",2011-07-20 06:43:00-04:00,AAN\n"
        "2,Goldman Sachs Updates on Car Parts\n"
        "Retailers,2011-07-21 07:00:00-04:00,AZO\n"
    )
    yol = tmp_path / "haber.csv"
    yol.write_text(icerik, encoding="utf-8")
    df, ozet = ham_oku(yol)
    assert ozet == {"onarilan_kayit": 2, "atilan_kayit": 0}
    assert list(df["hisse"]) == ["A", "AAN", "AZO"]
    assert df.loc[2, "baslik"] == "Goldman Sachs Updates on Car Parts Retailers"
    assert df.loc[1, "zaman_ham"] == "2011-07-20 06:43:00-04:00"


def test_haber_turu_onceligi():
    basliklar = pd.Series([
        "Goldman Sachs Downgrades Apple to Neutral",
        "Morgan Stanley Upgrades Tesla to Overweight",
        "JPMorgan Initiates Coverage On Zoom with Buy",
        "UBS Maintains Neutral on Agilent, Raises Price Target to $87",
        "Agilent Q2 Adj. EPS $0.71 Beats $0.61 Estimate",
        "Apple Announces New iPhone",
    ])
    assert list(haber_turu(basliklar)) == [
        "not_dusurme", "not_yukseltme", "kapsam_baslatma", "hedef_fiyat", "bilanco", "diger"]


def test_ters_nedensellik_kalibi():
    assert TERS_NEDENSELLIK.search("Agilent Technologies shares are trading higher after the company reported EPS")
    assert TERS_NEDENSELLIK.search("Boeing Shares Are Down 5% Following Report")
    assert not TERS_NEDENSELLIK.search("Wells Fargo Maintains Overweight on Agilent, Raises Price Target to $95")
