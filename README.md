# Finansal Haber Başlıklarında Duygu Analizi ve Hisse Senedi Getirileriyle İlişkisi

Etiketli finansal cümlelerle (Financial PhraseBank) bir duygu modeli eğitip yaklaşık 600 bin ABD hisse
senedi haber başlığına “olumlu / nötr / olumsuz” puanı veren, sonra bu puanları günlük hisse
getirileriyle karşılaştıran uçtan uca bir veri bilimi projesi.

**Ana soru:** Bir hisseyle ilgili haberin tonu, o hissenin o gün ve ertesi gün nasıl hareket ettiğini
açıklıyor mu? Bundan para kazanılabilir mi?

| Kod | Araştırma sorusu | Yöntem |
| --- | --- | --- |
| AS1 | Finansal cümlelerin duygusunu en iyi hangi yöntem sınıflandırıyor? | FPB üzerinde model karşılaştırması (Macro-F1) |
| AS2 | Model gerçek haber başlıklarında da işe yarıyor mu? | Elle etiketlenmiş başlıklar, upgrade/downgrade kontrolü |
| AS3 | Haberin tonu, hissenin o günkü hareketiyle ilişkili mi? | Olay çalışması (event study) |
| AS4 | Haberin tonu ertesi günü tahmin ediyor mu? | Bilgi katsayısı, regresyon, backtest |

İlerleme ve gün gün yapılanlar: **[ILERLEME.md](ILERLEME.md)**

## Veri

| Veri | Kaynak (Kaggle) | Kullanım |
| --- | --- | --- |
| Haber başlıkları (2009–2020) | `miguelaenlle/massive-stock-news-analysis-db-for-nlpbacktests` | `analyst_ratings_processed.csv` (saat bilgisi gerçek olan tek dosya) |
| Duygu etiketli cümleler | `ankurzing/sentiment-analysis-for-financial-news` (Financial PhraseBank, Malo vd. 2014) | `FinancialPhraseBank/Sentences_*Agree.txt` |
| Günlük fiyatlar | `jacksoncrow/stock-market-dataset` (Nisan 2020'ye kadar) | Düzeltilmiş kapanış (`Adj Close`), SPY kıyas endeksi |

Veri dosyaları repoda yoktur (`data/` klasörü `.gitignore`'da). `--adim indir` adımı üçünü de Kaggle'ın
herkese açık indirme bağlantısından indirir; Kaggle hesabı gerekmez. Financial PhraseBank
CC BY-NC-SA 3.0 lisanslıdır (ticari olmayan kullanım).

Çalışma dönemi **2010-01-01 → 2020-03-31** (fiyat seti 1 Nisan 2020'de bitiyor).

## Kurulum

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe --torch-backend=auto -r requirements.txt
```

uv yoksa: `python -m venv .venv` ve `.venv\Scripts\pip install -r requirements.txt` (GPU için PyTorch'u
https://pytorch.org adresindeki CUDA komutuyla kurun).

## Çalıştırma

```powershell
.venv\Scripts\python kod\main.py                      # 1. gün adımlarının hepsi (indir → kesif)
.venv\Scripts\python kod\main.py --adim fiyat         # tek adım
.venv\Scripts\python kod\main.py --yeniden            # çıktıları olan adımları da yeniden üret
.venv\Scripts\python kod\main.py --ram-gb 8           # bellek sınırını değiştir (varsayılan 12 GB)
.venv\Scripts\python -m pytest                        # birim testler
```

- **Kaldığı yerden devam:** çıktısı diskte olan adım atlanır; iş yarıda kesilirse aynı komut devam eder.
- **Bellek sınırı:** süreç ve alt süreçleri en fazla 12 GB RAM kullanabilir (Windows Job Object,
  `kod/bellek.py`). Sınır aşılırsa bilgisayar kilitlenmek yerine `MemoryError` alınır.
- Her çalıştırma `ciktilar/calisma_log.txt` dosyasına kaydedilir; adım özetleri
  `ciktilar/veri_ozeti.json` içinde toplanır.

| Adım | Ne yapar? | Çıktı |
| --- | --- | --- |
| `indir` | Üç Kaggle setini indirir | `data/raw/` |
| `haber` | Kırık satır onarımı, New York saati, dönem filtresi, genel liste başlıkları, tekrarlar, haber türü | `data/ara/haberler_temiz.parquet` |
| `duygu_veri` | FPB okuma (cp1252), uzlaşı düzeyi, tekrar/çelişki temizliği, %70/%15/%15 tabakalı bölme | `data/ara/fpb.parquet` |
| `fiyat` | Fiyatları zip içinden okuma, SPY takvimi, getiri, anormal getiri, veri hatası işaretleri | `data/ara/getiriler.parquet` |
| `olay_gunu` | Her habere olay günü atama (16:00 kesimi, yarım günler), fiyatlarla eşleme | `data/ara/haberler.parquet` |
| `kesif` | Keşifsel grafikler | `ciktilar/grafikler/` |

## Klasörler

```
kod/                    Python modülleri (ayarlar, bellek, kayit, indir, veri_haber, veri_duygu,
                        fiyat, olay_gunu, gorsellestirme, main)
testler/                pytest birim testleri (olay günü kuralı, kırık satır onarımı, filtreler)
ciktilar/grafikler/     rapor grafikleri
ciktilar/tablolar/      özet tablolar (veri hunisi, örnekler, adım özetleri)
data/                   ham ve ara veri (repoda yok)
```

## Temel kurallar

**Olay günü (t):** Haber bir işlem gününde kapanıştan (16:00, yarım günlerde 13:00, New York saati)
önce yayımlandıysa o gün; sonra, hafta sonu ya da tatilde yayımlandıysa bir sonraki işlem günü.
Böylece t kapanış fiyatı t'ye atanan bütün haberleri görmüş olur ve t+1 getirisi geleceği
kullanmadan tahmin edilebilir.

**Getiriler:** `r(t) = AdjClose(t) / AdjClose(t−1) − 1`, anormal getiri `AR(t) = r_hisse(t) − r_SPY(t)`.
Getiri hiçbir zaman eksik bir günün üstünden atlanarak hesaplanmaz.

## Kaynaklar

- Malo, P. vd. (2014). Good debt or bad debt: Detecting semantic orientations in economic texts. *JASIST*, 65(4).
- Araci, D. (2019). FinBERT: Financial sentiment analysis with pre-trained language models. *arXiv:1908.10063*.
- Huang, A. H., Wang, H. ve Yang, Y. (2023). FinBERT: A large language model for extracting information from financial text. *Contemporary Accounting Research*, 40(2).
- Loughran, T. ve McDonald, B. (2011). When is a liability not a liability? *The Journal of Finance*, 66(1).
- Tetlock, P. C. (2007). Giving content to investor sentiment. *The Journal of Finance*, 62(3).
- MacKinlay, A. C. (1997). Event studies in economics and finance. *Journal of Economic Literature*, 35(1).
