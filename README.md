# CopyGuard

Turkce ogrenci odevleri icin gelistirilmis, **local-first** calisan kopya/intihal tespit uygulamasi (**CopyGuard**).

## Dokümantasyon

Yapilandirilmis rehberler ve indeks: [docs/README.md](docs/README.md) (mimari ozeti, ortam degiskenleri ve `~/.kopya-tespit` yollari).

## Hizli Baslangic

```bash
# 1. Bagimliliklari yukle

make install

# 2. LLM (ve istege bagli model adlari) icin .env
cp .env.example .env
# KOPYA_TESPIT_OPENROUTER_API_KEY, istege bagli KOPYA_TESPIT_LLM_MODEL, KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL
# (detay: .env.example)

# 3. Frontend build + backend baslat (tek komut)
make start-all
```

Tarayicidan ac: **http://127.0.0.1:8000**

### Komutlar

| Komut | Aciklama |
|-------|----------|
| `make install` | Bagimliliklari yukle (uv + npm) |
| `make build` | Frontend build et |
| `make start` | Backend baslat |
| `make start-all` | Frontend build + backend (tek komut) |
| `make dev` | Gelistirme modu: frontend:3000 + backend:8000 |
| `make help` | Tum komutlari goster |

---

## Sistem Durumu

## Semih Repo Ozellik Takibi

- [x] Coklu format okuma: `.docx`, `.pdf`, `.pptx`, `.md`, `.txt`
- [x] Kapak sayfasi / kaynakca / sayfa artifact / tireli satir sonu temizligi
- [x] Corpus boilerplate temizligi
- [x] Hibrit risk skoru ve LOW/MED/HIGH risk bandi
- [x] Chunk/blok ortusme sinyali
- [x] Topic clustering ve konu anahtar kelimeleri
- [x] Gorsel raporlar: semantic heatmap, topic distribution, cluster plot, dendrogram
- [x] Export/HTML raporlari
- [x] Embedding disk cache optimizasyonu

### Semih Repo ile Birebir Parity Icin Kalanlar

- [x] PDF multi-column blocks-mode fallback.
- [x] Lock/hidden dosya atlama: `~$*.docx` ve hidden dosyalar atlanir.
- [x] Dokuman-duzeyi semantic cosine: `document_semantic_score` olarak kaydedilir.
- [ ] Aday uretimi: semih-repo within-cluster + top-K neighbor adaylari skorlar; mevcut sistem MinHash/embedding/TF-IDF/bolum sinyali esigiyle aday uretir.
- [x] Ayarlanabilir scoring/clustering: agirliklar, risk esikleri, `max_k`, `top_terms` UI/API settings uzerinden yonetilir.
- [x] Rapor parity: pair scores, per-document summary, high-risk CSV ve highlighted pair HTML endpointleri.
- [x] Gorsel parity: SVG yaninda PNG heatmap, topic distribution, PCA cluster plot ve hierarchical dendrogram endpointleri.

| Bilesen | Katman | Durum | Aciklama |
|---------|--------|-------|----------|
| **Metin Cikarimi** | Core | Calisiyor | `.docx` (python-docx), `.pdf` (pymupdf), `.pptx` (python-pptx), `.md`, `.txt` |
| **Metin Temizleme** | Core | Calisiyor | Kapak sayfasi, sayfa numaralari, hece bolunmeleri ve kaynakca temizligi |
| **Turkce Normalizasyon** | Core | Calisiyor | Unicode NFC, I/i duzeltmesi, noktalama temizligi |
| **Shingling** | Core | Calisiyor | k=5 kelimelik kayan pencere |
| **MinHash** | Core | Calisiyor | datasketch, 128 permutasyon; esik 0.15 (dusuruldu) |
| **Matcher** | Core | Calisiyor | Eslesen pasaj lokalizasyonu, karakter offset |
| **Bolum Tespiti** | Core | Calisiyor | `backend/core/sections.py`; TR+EN baslik pattern'leri ile 5 kanon bolum |
| **CLI** | Core | Calisiyor | `uv run python -m backend.core.cli ./ornek-odevler` |
| **Veritabani** | DB | Calisiyor | SQLite + SQLAlchemy async, `~/.kopya-tespit/app.db` |
| **Ayarlar** | DB | Calisiyor | `~/.kopya-tespit/config.json`, API'den okunabilir/yazilabilir |
| **Ders/Odev CRUD** | API | Calisiyor | Tum endpoint'ler aktif |
| **Dosya Yukleme** | API | Calisiyor | Multipart upload, MinHash + bolum tespiti otomatik hesaplaniyor |
| **Analiz Pipeline** | Pipeline | Calisiyor | Hibrit: MinHash + TF-IDF + embedding + bolum n-gram + bolum semantik + LLM; Tam AI: tum ciftleri OpenRouter ile |
| **TF-IDF Cosine** | Pipeline | Calisiyor | sklearn TF-IDF (1-2 gram, sublinear); kismi kopya sinyali; pair_keys'e eklendi |
| **Bolum N-gram** | Pipeline | Calisiyor | Bolum basligina gore ayrilmis metinlerde 5-gram Jaccard; pair_keys'e eklendi |
| **Bolum Semantik** | Pipeline | Calisiyor | Her bolum icin ayri embedding + cosine; max_section_semantic/ngram/label DB'ye kaydediliyor |
| **Blok/Chunk Ortuşme** | Pipeline | Calisiyor | Anlamsal chunk eslesmelerinden blok kapsami skoru uretiliyor |
| **Risk Skoru** | Pipeline/UI | Calisiyor | Hibrit skor + dusuk/orta/yuksek risk bandi |
| **Topic Clustering** | Pipeline/UI | Calisiyor | Belge embeddingleri ile konu kumesi + TF-IDF anahtar kelimeleri |
| **Rapor Export** | API | Calisiyor | CSV ve standalone HTML raporu endpointleri |
| **Gorsel Raporlar** | API/UI | Calisiyor | SVG semantic heatmap, topic distribution, cluster plot, dendrogram |
| **Canli Status** | API | Calisiyor | `/api/assignments/{id}/events` SSE progress takibi |
| **Web UI** | Frontend | Calisiyor | Oturum oturum run accordion, buyutmeli karsilastirma modali, koyu tema, responsive |
| **Embedding Layer** | AI | Calisiyor | Yerel sentence-transformers, cumle embedding'i, cosine similarity |
| **Embedding Cache** | AI | Calisiyor | Model+metin hash'i ile disk cache, tekrar analizlerde encode atlanir |
| **LLM Judge** | AI | Calisiyor | OpenRouter (httpx); TF-IDF/bolum skoru da LLM tetikleyebilir |
| **Eval / Benchmark** | Eval | Calisiyor | Ornek veri seti uzerinde precision/recall/F1 |
| **OCR / Taranmis PDF** | - | **Kapsam disi** | Gelecek versiyon hedefi |

---

## Tespit Katmanlari

Pipeline, asagidaki sinyalleri hesaplar ve bunlarin birlesiminden `pair_keys` kumesini olusturur. Her sinyal bagimsizdir; birinin yoklugu digerleri tarafindan telafi edilebilir.

| Sinyal | Neyi Yakalar | Esik (default) |
|--------|-------------|----------------|
| **MinHash Jaccard** | Buyuk olcude birebir kopyalar | ≥ 0.15 |
| **Embedding Cosine** | Paraphrase, anlam benzerligi | ≥ 0.85 (kayit); ≥ 0.70 (LLM tetik) |
| **Bolum N-gram Jaccard** | Tek bolumun birebir kopyalanmasi | ≥ 0.25 |
| **TF-IDF Cosine** | Kismi/teknik terim paylasimli kopyalar | ≥ 0.60 |
| **Bolum Semantik** | Bolum bazinda anlam benzerligi | — (bilgi amacli) |
| **Blok Ortuşme** | Kopyalanmis/paraphrase edilmis cumle bloklari | embedding eslesme kapsami |
| **Hibrit Risk Skoru** | Sinyalleri tek LOW/MED/HIGH kararına indirger | <0.40 dusuk, 0.40-0.65 orta, ≥0.65 yuksek |
| **LLM Hakem** | Kategori + aciklama (kelime_kopya/paraphrase/...) | tetik esikleri |

---

## Ornek Odev Dosyalari

Proje koku altinda `ornek-odevler/` klasorunde 3 farkli senaryoyu kapsayan 9 adet `.docx` dosyasi bulunur.

### Yapay Zeka konusu

| Dosya | Ogrenci | Tip |
|-------|---------|-----|
| `yapay_zeka_original.docx` | Ahmet Yilmaz | **Orijinal** |
| `yapay_zeka_kopya.docx` | Mehmet Demir | Kelime degisikligi ile kopya |
| `yapay_zeka_paraphrase.docx` | Elif Arslan | Anlam ayni, kelimeler tamamen farkli |
| `yapay_zeka_kismi.docx` | Can Yildiz | Kismi kopya (2 paragraf birebir, geri kalan ozgun) |

### Iklim Degisikligi konusu

| Dosya | Ogrenci | Tip |
|-------|---------|-----|
| `iklim_degisikligi_original.docx` | Zeynep Sahin | **Orijinal** |
| `iklim_degisikligi_kopya.docx` | Cem Aksoy | Yuksek benzerlik, kelime swap'leri |
| `iklim_degisikligi_ortak_kaynak.docx` | Pinar Demir | Ayni IPCC/Paris referanslari, bagimsiz dil |

### Negatif kontrol

| Dosya | Ogrenci | Tip |
|-------|---------|-----|
| `veri_yapilari.docx` | Ayse Kaya | Tamamen alakasiz konu |
| `algoritma_bagimsiz.docx` | Mert Yildirim | Akraba ama bagimsiz yazim |

### Beklenen skor aralikları

| Cift | MinHash | TF-IDF | Aciklama |
|------|---------|--------|----------|
| iklim_original ↔ iklim_kopya | ~0.62 | ~0.80 | Birebir paragraf var |
| yapay_zeka_original ↔ kopya | ~0.25 | ~0.65 | Kelime swap'li kopya |
| yapay_zeka_original ↔ kismi | ~0.13 | ~0.71 | TF-IDF ve bolum n-gram yakalar |
| yapay_zeka_paraphrase ↔ * | ~0.00 | ~0.20 | Embedding/LLM gerekir |

---

## Detayli Sistem Mimarisi

### 1. Core Engine — MinHash

Yerel, API anahtari gerektirmeyen katman. `.docx`/`.pdf`/`.pptx`/`.md`/`.txt` cikarimi, Turkce normalizasyon, k=5 shingling, 128-permutasyonlu MinHash, LSH aday tespiti.

### 2. Bolum Tespiti (`backend/core/sections.py`)

Upload sirasinda her dosya icin `detect_sections()` cagrilir. TR + EN regex pattern'leri ile 5 kanon bolum tanir:
`problem`, `literature`, `results`, `limitations`, `future_work`.

Sonuc `submissions.sections_json` kolonuna JSON olarak yazilir.

### 3. Pipeline — Hibrit Orkestrasyon

`backend/pipeline/orchestrator.py`:

1. **MinHash aday tespiti** → `minhash_scores` sozlugu
2. **Embedding + semantik esleme** → `semantic_results`
3. **Bolum embedding** (toplu, LRU-cached model) → `section_embs_by_sub`
4. **Bolum n-gram** (O(n²) ama ucuz string op) → `section_ngram_pairs`
5. **TF-IDF cosine** (`sklearn`, sparse, senkron `to_thread`) → `tfidf_scores`
6. `pair_keys = MinHash ∪ embedding ∪ bolum-n-gram ∪ TF-IDF`
7. Her pair icin: tum sinyal skorlari, bolum breakdown, LLM (kosul sagliyorsa)

### 4. Embedding Layer

Yerel `sentence-transformers` (`intfloat/multilingual-e5-large`, ~2 GB ilk indirme). Hem cumle embeddingi (genel semantic) hem bolum embeddingi (bolum-duzey semantic) icin ayni LRU-cached model kullanilir.

### 5. LLM Judge (OpenRouter)

Tetik kosullari: `minhash ≥ 0.15 OR embedding ≥ 0.70 OR bolum_n-gram ≥ 0.50 OR tfidf ≥ 0.75`. API key yoksa atlanir. Kategoriler: `kelime_kopya / paraphrase / ortak_kaynak / rastlanti`.

### 6. Veri Modeli

Yeni kolonlar (mevcut DB'ye migration ile eklenir):
- `submissions.sections_json` — bolum metinleri JSON
- `similarity_pairs.tfidf_score` — TF-IDF cosine
- `similarity_pairs.max_section_semantic` — en yuksek bolum semantik skoru
- `similarity_pairs.max_section_ngram` — en yuksek bolum n-gram Jaccard
- `similarity_pairs.max_section_label` — en yuksek skora sahip bolum adi
- `similarity_pairs.section_breakdown` — bolum bazinda detay JSON

### 7. Veritabani ve Veri Yolu

```
~/.kopya-tespit/
├── app.db          # SQLite veritabani
├── config.json     # Model, threshold ve UI ayarlari (API key icermez)
├── uploads/        # Yuklenen dosyalar
│   └── {assignment_id}/
│       └── {submission_id}_{dosya_adi}
└── models/         # HuggingFace model cache
```

---

## Web UI Kullanimi

### Ana Ekran

- **Sol sidebar:** Dersler ve odevler listesi
- **Sag ana panel:**
  - Sol: Dosya yukleme + analiz + run accordion (oturum oturum ayirilmis ciftler)
  - Sag: Karsilastirma goruntuleyici (buyutme butonu ile tam ekran modal)

### Adim Adim

1. **Ders olustur:** Sol menude `+` butonu
2. **Odev olustur:** Secili ders altinda `+` butonu
3. **Dosya yukle:** `.docx`, `.pdf`, `.pptx`, `.md` veya `.txt`
4. **Analiz modu sec:** Hibrit hizli / Tam AI / Ikisini karsilastir
5. **Analizi baslat:** En az 2 dosya sonrasi
6. **Oturuma gore ciftleri gor:** Her analiz run'i kendi accordion basliginda acilip kapanir
7. **Karsilastir:** `Incele` butonu → sag panelde yan yana metin
8. **Buyut:** Karsilastirma paneli ustundeki `⤢` ikonu → tam ekran modal
9. **Isaretle:** `Flag` / `Incelendi` durum guncelle

### Ayarlar

Navbar disli: LLM model/API base/max token/temperature, embedding modeli, 6 esik degeri (MinHash, Embedding, LLM tetik x2, Bolum n-gram, TF-IDF).

---

## API Ozeti

| Method | Path | Aciklama |
|--------|------|----------|
| GET | `/api/health` | Saglik kontrolu |
| GET | `/api/courses` | Tum dersleri listele |
| POST | `/api/courses` | Ders olustur |
| GET | `/api/courses/{id}` | Ders detayi + odev listesi |
| PATCH | `/api/courses/{id}` | Ders guncelle |
| DELETE | `/api/courses/{id}` | Ders sil (cascade) |
| POST | `/api/courses/{id}/assignments` | Odev olustur |
| GET | `/api/assignments/{id}` | Odev detayi + dosya listesi |
| PATCH | `/api/assignments/{id}` | Odev guncelle |
| DELETE | `/api/assignments/{id}` | Odev sil |
| POST | `/api/assignments/{id}/submissions` | Dosya yukle (multipart) |
| DELETE | `/api/submissions/{id}` | Dosya sil |
| POST | `/api/assignments/{id}/analyze` | Analiz baslat; body: `{"mode":"hybrid\|full_ai\|both"}` |
| POST | `/api/assignments/{id}/reset-analysis` | Analiz sifirla |
| GET | `/api/assignments/{id}/events` | SSE canli analiz durumu |
| GET | `/api/assignments/{id}/status` | Analiz durumu + progress |
| GET | `/api/assignments/{id}/runs` | Analiz run gecmisi |
| GET | `/api/assignments/{id}/runs/compare` | Son Hibrit vs Tam AI karsilastirma |
| GET | `/api/assignments/{id}/pairs` | Supheli cift listesi (`?run_id=`) |
| GET | `/api/assignments/{id}/report.csv` | CSV rapor indir (`?run_id=` opsiyonel) |
| GET | `/api/assignments/{id}/report.html` | Standalone HTML rapor (`?run_id=` opsiyonel) |
| GET | `/api/assignments/{id}/visuals/semantic-heatmap.svg` | Semantik benzerlik heatmap SVG (`?run_id=` opsiyonel) |
| GET | `/api/assignments/{id}/visuals/topic-distribution.svg` | Konu dagilimi SVG |
| GET | `/api/assignments/{id}/visuals/cluster-plot.svg` | Topic cluster plot SVG |
| GET | `/api/assignments/{id}/visuals/dendrogram.svg` | Topic dendrogram SVG |
| GET | `/api/pairs/{id}` | Cift detayi + tam metin |
| PATCH | `/api/pairs/{id}` | reviewed/flagged guncelle |
| GET | `/api/settings` | Ayarlari oku |
| PUT | `/api/settings` | Ayarlari guncelle |
| POST | `/api/settings/test-llm` | OpenRouter baglanti testi |
| POST | `/api/settings/test-embedding` | Yerel embedding modeli testi |

---

## Gelistirme

```bash
# Test
uv run pytest

# Lint
uv run ruff check backend tests

# Frontend build
make build

# Gelistirme modu (hot-reload)
make dev
```

## Eval / Benchmark

```powershell
uv run python -m backend.eval.benchmark
uv run python -m backend.eval.benchmark --json
uv run python -m backend.eval.benchmark --threshold 0.15
```

## Bilinen Sinirlar

- **Taranmis PDF / OCR:** Desteklenmez
- **Bolum tespiti:** Basliksiz veya serbest formatlı odevlerde (`ornek-odevler` gibi) sifir bolum donebilir; diger sinyaller devreye girer
- **TF-IDF / MinHash:** Cok kisa metinlerde (<200 kelime) sinyal zayif kalabilir

## Sonraki Adimlar

1. Eval: TF-IDF + bolum sinyallerini ablation tablosuna ekle
2. UI: Bolum breakdown paneli (hangi bolumun kopya oldugunu goster)
3. Karsilastirma modali: pasaj navigasyonu (J/K klavye kisayolu)
4. OCR destegi
