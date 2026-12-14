# İlerleme Kaydı

Projenin gün gün nasıl ilerlediği, hangi kararın neden alındığı ve hangi rakamların nereden geldiği bu
dosyada tutulur. Her çalışma gününün sonunda güncellenir.

Plan: `Proje_Plani.pdf`'teki 4 haftalık plan **4 güne** sıkıştırıldı (karar: 14 Aralık 2026).
Proje sonunda Türkçe bir **rapor** teslim edilecek.

| Gün | Aşama | Durum | Tarih |
| --- | --- | --- | --- |
| 1 | Veri: indirme, temizlik, fiyatlar, olay günü, keşifsel grafikler | ✅ Tamamlandı | 14 Aralık 2026 |
| 2 | Duygu modelleri (AS1, AS2) ve başlıkların skorlanması | ⏳ Sırada | |
| 3 | Analiz: olay çalışması, öngörü testi, backtest (AS3, AS4) | ⏳ | |
| 4 | Rapor (+ gerekirse sunum), son temizlik | ⏳ | |

**Çalışma kuralları**

- Bütün kod en fazla **12 GB RAM** kullanır (`kod/bellek.py`, `main.py --ram-gb`). Gün 1'in tepe
  kullanımı 2,1 GB oldu.
- Her adım çıktısını diske yazar; yarıda kalırsa aynı komut kaldığı yerden devam eder.
- Plan dışı bir karar gerekirse önce sorulur.

---

## Gün 1 — Veri (14 Aralık 2026) ✅

### Yapılanlar

- [x] **Ortam:** `uv venv --python 3.12 .venv`. Python 3.12.16, pandas 3.1.2, numpy 2.5.5,
  scikit-learn 1.10.0, PyTorch 2.15.0+cu132 (RTX 4050 görülüyor), transformers 5.27.1.
- [x] **12 GB bellek sınırı:** `kod/bellek.py` (Windows Job Object). Test: 1 GB sınırla 2 GB ayırmak
  `MemoryError` verdi; normal kullanımda tepe ölçümü doğru (0,6 GB ayırma → 0,6 GB).
- [x] **İndirme:** `kod/indir.py`. Fiyat seti (`data/raw/prices/stock-market-dataset.zip`, 548 MB)
  açılmadan, içinden okunuyor. Haber ve duygu setleri önceden indirilmişti.
- [x] **Haber temizliği:** `kod/veri_haber.py` → `data/ara/haberler_temiz.parquet`
- [x] **FPB hazırlığı:** `kod/veri_duygu.py` → `data/ara/fpb.parquet` (plana göre 2. gündü, veri işi
  olduğu için öne alındı)
- [x] **Fiyatlar ve getiriler:** `kod/fiyat.py` → `data/ara/getiriler.parquet`, `hisse_bilgi.parquet`
- [x] **Olay günü ataması:** `kod/olay_gunu.py` → `data/ara/haberler.parquet`
- [x] **Keşifsel grafikler:** `kod/gorsellestirme.py` → `ciktilar/grafikler/01…06`
- [x] **Birim testler:** `testler/` altında 16 test (olay günü kuralı, PDF örnekleri, yarım günler,
  kırık satır onarımı, filtre kalıpları) → hepsi geçiyor
- [x] **Git hazırlığı:** `.gitignore` (veri, `.venv`, log, modeller dışarıda), `.gitattributes`,
  `README.md`, `requirements.txt`, `pytest.ini`

Çalışma süreleri: haber 49 sn, FPB 9 sn, fiyat 44 sn, olay günü 18 sn, grafikler 2 sn.

### Veri hunisi (`ciktilar/tablolar/veri_hunisi.csv`)

| Adım | Kalan satır | Not |
| --- | ---: | --- |
| Geçerli kayıtlar (onarılmış) | 1.399.179 | 1.289 kırık kayıt onarıldı, hiçbiri atılmadı |
| Dönem: 2010-01-01 → 2020-03-31 | 1.339.035 | |
| Genel liste başlıkları çıkarıldı | 892.238 | ≥5 hissede geçen 407.690 + liste kalıbı 27.931 + ikincil anma 11.176 |
| Birebir tekrarlar çıkarıldı | 890.168 | aynı başlık + dakika + hisse |
| Fiyat verisi olan hisselerin haberleri | 684.028 | 3.980 hisse · 599.377 tekil başlık |
| Olay gününde getirisi olan | 673.426 | ≈438.928 (hisse, olay günü) çifti |

### Kararlar ve bulgular

1. **Haber dosyası `analyst_ratings_processed.csv`.** Saat bilgisi gerçek olan tek dosya. Kırık
   satırlar (başlığında tırnaksız satır sonu olan kayıtlar) bir sonraki satırla birleştirilerek
   onarıldı: 1.289 kayıt, kayıp yok.
2. **Genel liste filtresi üç kurala çıktı.** İlk kural (aynı başlık ≥ 5 hissede) “Earnings Scheduled
   For May 13” gibi tarihli liste başlıklarını kaçırıyordu. İlk eklenen kalıp listesi ise fazla
   sertti; “Time Warner Cable Hits 52-Week Low of $59.45” gibi tek hisseli başlıkları da siliyordu.
   Son hali:
   - (a) ≥ 5 hisse eşiği,
   - (b) yalnızca açıkça liste olan kalıplar,
   - (c) **ikincil anma:** başlıkta “(AZN, GSK, NVS)” gibi kod listesi varsa haber sadece ilk hisseye
     aittir, diğer kopyalar çıkar.
   Rastgele örnekler `ciktilar/tablolar/genel_kalip_ornekleri.csv` içinde.
3. **FPB için orijinal `.txt` dosyaları (cp1252).** `all-data.csv` ile aynı 4.846 cümle, aynı sıra ve
   aynı etiketler. 111 fark yalnızca kaynakta zaten bozuk olan Fin harflerinden geliyor. `.txt`
   dosyaları uzlaşı düzeyini de veriyor. 6 tekrar ve 2 çelişkili cümle (4 satır) çıkarıldı →
   **4.836 cümle**: olumsuz 604, nötr 2.871, olumlu 1.361. Tabakalı bölme (tohum 42): eğitim 3.385,
   doğrulama 725, test 726.
4. **Fiyatlar:** 5.810 hisseden **3.980**'i bulundu (temiz haber satırlarının %76,8'i). İşlem günü
   takvimi SPY'dan alındı: 2.621 gün, 2009-11-02 → 2020-04-01. Takvim dışı fiyat satırı yok. Hisse
   kendi tarih aralığında 6.694 eksik gün NaN bırakıldı; getiri boşluğun üstünden atlanarak
   hesaplanmıyor. Bulunamayan hisseler haber sayısıyla birlikte
   `ciktilar/tablolar/fiyat_bulunamayan_hisseler.csv` içinde.
5. **Veri hataları işaretlendi, silinmedi.**
   - **`supheli`:** 291 “sıçrayıp ertesi gün tamamen geri dönen” gün ve aşırı gün sayısı ≥ 20 olan
     10 hisse (CCX, CRC, MOMO, NETE, PED, SPCB, SRNE, SUN, TXMD, VBIV). Örneğin CCX'in fiyatı gün aşırı
     0,04 $ ile 800 $ arasında gidip geliyor. Toplam 26.256 satır (%0,3).
   - **`asiri`:** |r| > %50 olan 2.171 gün ayrı bir işaret; bunların bir kısmı gerçek haber tepkisi
     olabilir. Analizde `supheli` hariç tutulacak ve budama (winsorize) ile sağlamlık testi yapılacak.
6. **Olay günü kuralı:** 16:00 kesimi, yarım günlerde 13:00. Dönemde 24 yarım gün var: Şükran
   Günü'nün ertesi, 24 Aralık ve 3 Temmuz. Haberlerin **%20,6**'sı ertesi işlem gününe kaydı. Yayın
   anı dağılımı: açılış öncesi %43,8, seans içi %36,0, kapanış sonrası %18,8, hafta sonu %1,2, tatil
   %0,24, yarım gün 13:00 sonrası %0,02. Gerçek örnekler (Şükran Günü haftası 2019, her durum bir
   kez) `ciktilar/tablolar/olay_gunu_ornekleri.csv` içinde.
   - PDF'teki Mayıs 2020 örnekleri fiyat takviminin dışında kalıyor (takvim 1 Nisan 2020'de
     bitiyor). Bu yüzden Mayıs 2020 takvimiyle birim test olarak doğrulandı
     (`testler/test_olay_gunu.py`).
7. **İşaretler:**
   - `ters_nedensellik`: “shares are trading higher/lower…” gibi fiyatı anlatan başlıklar, 11.476
     tane.
   - `haber_turu` (fiyatlı haberlerde): bilanço %18,5, hedef fiyat/not koruma %8,2, not düşürme
     %4,8, not yükseltme %4,4, kapsam başlatma %3,8, diğer %60,3.

### Plandan sapmalar

- FPB hazırlığı 2. günden 1. güne alındı.
- PDF'teki ön rakamlar (712.908 satır, 3.991 hisse) güncellendi. Sebebi onarılan kayıtlar ve
  genişletilen genel liste filtresi; yeni rakamlar 684.028 satır ve 3.980 hisse.
- Olay günü kuralına yarım gün (13:00) eklendi.
- Olay günü ataması PDF'teki `birlestir.py` yerine `olay_gunu.py` modülünde. (Hisse, gün) paneli 3.
  günde kurulacak.

### Rapor için not edilen sınırlılıklar

- Fiyat seti Nisan 2020'de alınmış bir kopya. O tarihten önce borsadan çıkan şirketler (ör. 2019'da
  satın alınan CELG) yok; haber satırlarının %23'ünün fiyatı bulunamadı (hayatta kalma yanlılığı).
- Haber türü sınıflaması anahtar kelimeye dayalı ve kaba (%60 “diğer”).
- Sembol değişimi / yeniden kullanımı riski (ör. CCX gibi karışık veriler `supheli` ile yakalandı).

---

## Gün 2 — Duygu modelleri (plan)

- [ ] M1: TF-IDF + Lojistik Regresyon, M2: TF-IDF + Doğrusal SVM (sınıf ağırlıklı)
- [ ] M0: Loughran-McDonald sözlüğü (opsiyonel; sözlük dosyasının indirilmesi gerekir)
- [ ] M3: FinBERT-tone (`yiyanghkust/finbert-tone`), eğitimsiz (zero-shot)
- [ ] M4: DistilRoBERTa ince ayar (GPU, ara kayıtlı)
- [ ] Değerlendirme: doğruluk, Macro-F1, karmaşıklık matrisi; test kümesi ve `%100` uzlaşı alt kümesi
- [ ] Upgrade/downgrade kontrolü (≈30 bin + ≈33 bin başlık)
- [ ] 300 başlıklık elle etiketleme dosyası (`etiketleme/elle_300.csv`) — etiketlemeyi Cihan yapacak
  (≈1–1,5 saat)
- [ ] En iyi modelle ≈600 bin tekil başlığın skorlanması (parça parça, kaldığı yerden devam)

## Gün 3 — Analiz (plan)

- [ ] (Hisse, olay günü) paneli: haber sayısı, ortalama duygu, olumlu/olumsuz oranı, haber türü
- [ ] Olay çalışması: CAR(−5, +5), olumlu/olumsuz ve haber türü kırılımı
- [ ] Öngörü: günlük bilgi katsayısı (IC) ve regresyon
- [ ] Backtest: eşikler 2010–2017'de seçilir, 2018–2020Q1'de bir kez test edilir; maliyet 10 baz puan
- [ ] Sağlamlık: `supheli` hariç, budama, 15:30 kesimi, ters nedensellik başlıkları hariç, COVID dönemi ayrı

## Gün 4 — Rapor (plan)

- [ ] Türkçe rapor (.docx): iskelet `Proje_Plani.pdf` Bölüm 11
- [ ] README son hali, gerekirse sunum
