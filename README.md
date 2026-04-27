# Kopya Tespit

Turkce ogrenci odevleri icin gelistirilmis, **local-first** calisan kopya/intihal tespit uygulamasi.

## Hizli Baslangic

```powershell
# 1. Bagimliliklari yukle
uv sync
npm --prefix frontend install

# 2. Frontend'i build et
npm --prefix frontend run build

# 3. LLM (ve istege bagli model adlari) icin .env
Copy-Item .env.example .env
# KOPYA_TESPIT_OPENROUTER_API_KEY, istege bagli KOPYA_TESPIT_LLM_MODEL, KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL
# (detay: .env.example)

# 4. Calistir
uv run python -m backend.main
```

Tarayicidan ac: **http://127.0.0.1:8000**

---

## Sistem Durumu

| Bilesen | Katman | Durum | Aciklama |
|---------|--------|-------|----------|
| **Metin Cikarimi** | Core | Calisiyor | `.docx` (python-docx), `.pdf` (pymupdf) |
| **Turkce Normalizasyon** | Core | Calisiyor | Unicode NFC, I/i duzeltmesi, noktalama temizligi |
| **Shingling** | Core | Calisiyor | k=5 kelimelik kayan pencere |
| **MinHash** | Core | Calisiyor | datasketch, 128 permutasyon |
| **Matcher** | Core | Calisiyor | Eslesen pasaj lokalizasyonu, karakter offset |
| **CLI** | Core | Calisiyor | `uv run python -m backend.core.cli ./ornek-odevler` |
| **Veritabani** | DB | Calisiyor | SQLite + SQLAlchemy async, `~/.kopya-tespit/app.db` |
| **Ayarlar** | DB | Calisiyor | `~/.kopya-tespit/config.json`, API'den okunabilir/yazilabilir |
| **Ders/Ödev CRUD** | API | Calisiyor | Tum endpoint'ler aktif |
| **Dosya Yukleme** | API | Calisiyor | Multipart upload, MinHash imzasi otomatik hesaplaniyor |
| **Analiz Pipeline** | Pipeline | Calisiyor | Hibrit mod: MinHash + embedding aday cift bulma; Tam AI mod: tum ciftleri OpenRouter ile karsilastirma |
| **Canli Status** | API | Calisiyor | `/api/assignments/{id}/events` SSE progress takibi, `/status` tekil sorgu |
| **Web UI** | Frontend | Calisiyor | Dashboard, sidebar, upload, compare, koyu tema, settings modal |
| **Embedding Layer** | AI | Calisiyor | Yerel sentence-transformers, cumle embedding'i, cosine similarity |
| **LLM Judge** | AI | Calisiyor | OpenRouter (httpx) uzerinden JSON cikti; API key yoksa atlanir |
| **Eval / Benchmark** | Eval | Calisiyor | Ornek veri seti uzerinde precision/recall/F1 |
| **OCR / Taranmis PDF** | - | **Kapsam disi** | Gelecek versiyon hedefi |

---

## Ornek Odev Dosyalari

Proje koku altinda `ornek-odevler/` klasorunde 3 farkli senaryoyu kapsayan 9 adet `.docx` dosyasi bulunur. `generate_samples.py` calistirilarak yeniden uretilebilir.

### Yapay Zeka konusu

| Dosya | Ogrenci | Tip |
|-------|---------|-----|
| `yapay_zeka_original.docx` | Ahmet Yilmaz | **Orijinal** |
| `yapay_zeka_kopya.docx` | Mehmet Demir | Kelime degisikligi ile kopya |
| `yapay_zeka_paraphrase.docx` | Elif Arslan | Anlam ayni, kelimeler tamamen farkli (paraphrase) |
| `yapay_zeka_kismi.docx` | Can Yildiz | Kismi kopya (2 paragraf birebir, geri kalan ozgun) |

### Iklim Degisikligi konusu

| Dosya | Ogrenci | Tip |
|-------|---------|-----|
| `iklim_degisikligi_original.docx` | Zeynep Sahin | **Orijinal** |
| `iklim_degisikligi_kopya.docx` | Cem Aksoy | Yuksek benzerlik, kelime swap'leri |
| `iklim_degisikligi_ortak_kaynak.docx` | Pinar Demir | Ayni IPCC/Paris referanslari, tamamen bagimsiz dil |

### Negatif kontrol / akraba konular

| Dosya | Ogrenci | Tip |
|-------|---------|-----|
| `veri_yapilari.docx` | Ayse Kaya | Tamamen alakasiz konu |
| `algoritma_bagimsiz.docx` | Mert Yildirim | Veri yapilari ile akraba ama bagimsiz yazim |

### Beklenen MinHash Jaccard skorlari

| Cift | Jaccard | Yorum |
|------|---------|-------|
| iklim_original ↔ iklim_kopya | ~0.62 | Birebir paragraf var, kolay tespit |
| yapay_zeka_original ↔ yapay_zeka_kopya | ~0.25 | Kelime swap'li kopya, tespit edilir |
| yapay_zeka_original ↔ yapay_zeka_kismi | ~0.16 | Kismi kopya, esik altinda → embedding/LLM gerekir |
| yapay_zeka_paraphrase ile her sey | ~0.00 | Paraphrase MinHash'ten kacar (LLM/embedding katmani gerekecek) |
| iklim_ortak_kaynak ↔ iklim_original | ~0.00 | Ortak kaynak ama bagimsiz dil (LLM yargi gerekir) |
| algoritma ↔ veri_yapilari | ~0.00 | Akraba konular, bagimsiz yazim |

Bu daginim, MinHash katmaninin gucunu ve sinirlarini ayni anda gosterir; sonradan eklenecek embedding ve LLM katmanlari ozellikle paraphrase ve ortak kaynak ciftlerini yakalamak icin tasarlanmistir.

**CLI ile test:**
```powershell
uv run python -m backend.core.cli ./ornek-odevler
```

---

## Detayli Sistem Mimarisi

### 1. Core Engine (Katman 1 — MinHash)

**Calismasi icin gerekenler:** Sadece Python bagimliliklari (`uv sync`). Ekstra konfigurasyon yok.

Bu katman tamamen yerel calisir, API anahtari veya internet gerektirmez.

- `.docx` ve `.pdf` dosyalarindan duz metin cikarir
- Turkce karakterlere ozel normalizasyon uygular (I/i, noktalama)
- k=5 kelimelik shingle'lar uretir
- datasketch.MinHash ile 128 permutasyonlu imza olusturur
- LSH (Locality-Sensitive Hashing) ile aday ciftleri bulur
- Jaccard benzerligi ile skor hesaplar (> 0.20 esik)

### 2. Pipeline (Katman 2 — Orkestrasyon)

**Calismasi icin gerekenler:** `uv sync` + veritabani olusmus olmali. Ilk calistirmada otomatik olusturulur.

- Yeni analizi baslatinca eski `similarity_pairs` kayitlarini temizler
- Tum submission'lari okur, MinHash imzalarini deserialize eder
- Aday ciftleri ayarlardaki MinHash Jaccard esigine gore LSH ile bulur, eslesen pasajlari lokalize eder
- Sonuclari `similarity_pairs` tablosuna yazar (50 pasaja kadar)
- Progress takibi: backend ilerledikce SSE ile UI'a iletilir

### 3. Embedding Layer (Katman 3)

**Calismasi icin gerekenler:**
1. `uv sync` (sentence-transformers zaten pyproject.toml'da)
2. Ilk calistirmada ~2 GB model indirir (`intfloat/multilingual-e5-large`)
3. Model `~/.kopya-tespit/models/` altinda cache'lenir

Bu katman pipeline'a baglidir:
- Cumle segmentasyonu (`backend/ai/embeddings.py`)
- `sentence-transformers` ile yerel embedding vektoru uretimi
- N×M cosine similarity matrisi (`backend/ai/semantic_match.py`)
- Ciftin embedding skoru tek bir maksimum cumle skoru degildir; tekil guclu cumle eslesmeleri belge kapsami ile agirliklandirilir
- `embedding_chunks` tablosuna numpy vektorleri yazma
- Semantik eslesen pasajlari `kind: "semantic"` olarak UI'a gonderme

### 4. LLM Judge (Katman 4)

**Calismasi icin gerekenler:**
1. [OpenRouter](https://openrouter.ai/) uzerinden bir API key (sk-or-v1-...)
2. Proje kokundeki `.env` dosyasina `KOPYA_TESPIT_OPENROUTER_API_KEY=...` (istege bagli: `KOPYA_TESPIT_LLM_MODEL`, `KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL` ve bkz. `.env.example`)
3. Ag baglantisi (OpenRouter, OpenAI uyumlu chat-completions API saglar)

Uygulanan:
- `backend/ai/llm_client.py` — OpenRouter chat-completions client (httpx)
- `backend/ai/llm_judge.py` — JSON parse/validasyon ve kategori map'i
- `backend/ai/prompts.py` — Turkce prompt sablonlari, JSON sema
- Hibrit modda her supheli cift icin tek cagri: MinHash + embedding skorlariyla birlikte
- Tam AI modda her dosya cifti dogrudan OpenRouter'a gonderilir; MinHash/embedding aday filtresi kullanilmaz
- "Ikisini karsilastir" modu Hibrit ve Tam AI icin iki ayri run kaydi olusturur; UI farkli karar verilen ciftleri gosterir
- Her analiz run'i ayri saklanir; farkli modeller/zamanlar arasindaki sonuc degisimleri sonradan incelenebilir
- Tam AI modu `kanitlar` listesindeki AI alintilarini metinde bulup UI'da isaretlemeye calisir
- Tam AI metin limiti `full_ai_max_chars_per_submission` ayari veya `KOPYA_TESPIT_LLM_FULL_AI_MAX_CHARS_PER_SUBMISSION` ile degisir
- OpenRouter `429 Too Many Requests` donerse `Retry-After` basligi dikkate alinir; `.env` uzerinden `KOPYA_TESPIT_LLM_MAX_RETRIES`, `KOPYA_TESPIT_LLM_RETRY_*` ve `KOPYA_TESPIT_LLM_REQUEST_DELAY_SECONDS` ile yavaslatma ayarlanabilir
- OpenRouter `402 Payment Required` donerse run basarisiz olarak kaydedilir; bu genellikle hesap bakiyesi/kredi/model ucreti sorunudur
- Kategori: `kelime_kopya` / `paraphrase` / `ortak_kaynak` / `rastlanti`
- Anonimlestirme: prompt'a ogrenci adi/numarasi gonderilmez
- API key yoksa LLM adimi atlanir; MinHash/embedding sonuclari yine kaydedilir

> API key koda veya veritabanina yazilmaz. `.env` dosyasi `.gitignore` icindedir; repo'ya sadece `.env.example` girer.

> Embedding ve LLM bu projede ayri tutulur. OpenRouter embedding sunmaz; bu yuzden vektor uretimi her zaman yerel `sentence-transformers` ile yapilir, sadece LLM yargi cagrilari OpenRouter'a gider.

### 5. Veritabani ve Veri Yolu

```
~/.kopya-tespit/
├── app.db          # SQLite veritabani (6 tablo)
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
- **Sag ana panel (iki sutun):**
  - Sol sutun: Dosya yukleme + analiz + supheli ciftler
  - Sag sutun: Karsilastirma goruntuleyici

### Adim Adim

1. **Ders olustur:** Sol menude "Dersler" yanindaki `+` butonu
2. **Odev olustur:** Secili ders altinda "Odevler" yanindaki `+` butonu
3. **Dosya yukle:** `.docx` veya `.pdf` dosyalarini surukle birak veya sec
4. **Analiz modu sec:** "Hibrit hizli", "Tam AI" veya "Ikisini karsilastir" secenegini belirle
5. **Analizi baslat:** En az 2 dosya yuklendikten sonra "Analizi baslat" butonu
6. **Sonuclari gor:** "Supheli ciftler" listesinde cikan eslesmeleri incele
7. **Karsilastir:** `Incele` butonuyla iki metni yan yana ac, eslesen pasajlari gor
8. **Isaretle:** `Flag` / `Incelendi` butonlariyla durum guncelle

### Ayarlar

Navbar'daki disli cark simgesinden ayarlar modal'ini ac:
- **LLM Saglayici (OpenRouter):** Model adi, API base, env key durumu, max token, temperature, Tam AI karakter limiti
- **Embedding:** Yerel `sentence-transformers` modeli
- **Esik Degerleri:** 4 adet threshold slider'i (MinHash, Embedding, LLM tetikleme)

---

## API Ozeti

| Method | Path | Aciklama |
|--------|------|----------|
| GET | `/api/health` | Saglik kontrolu |
| GET | `/api/courses` | Tum dersleri listele |
| POST | `/api/courses` | Ders olustur |
| GET | `/api/courses/{id}` | Ders detayi + odev listesi |
| PATCH | `/api/courses/{id}` | Ders guncelle (ad, egitmen) |
| DELETE | `/api/courses/{id}` | Ders sil (cascade) |
| POST | `/api/courses/{id}/assignments` | Odev olustur |
| GET | `/api/assignments/{id}` | Odev detayi + dosya listesi |
| PATCH | `/api/assignments/{id}` | Odev guncelle (baslik, aciklama) |
| DELETE | `/api/assignments/{id}` | Odev sil (dosyalar dahil) |
| POST | `/api/assignments/{id}/submissions` | Dosya yukle (multipart) |
| DELETE | `/api/submissions/{id}` | Dosya sil |
| POST | `/api/assignments/{id}/analyze` | Analiz baslat (arka planda); body: `{"mode":"hybrid"}`, `{"mode":"full_ai"}` veya `{"mode":"both"}` |
| POST | `/api/assignments/{id}/reset-analysis` | Analiz sonucunu sifirla, yuklenen dosyalari koru |
| GET | `/api/assignments/{id}/events` | SSE canli analiz durumu |
| GET | `/api/assignments/{id}/status` | Analiz durumu + progress |
| GET | `/api/assignments/{id}/runs` | Analiz run gecmisi |
| GET | `/api/assignments/{id}/runs/compare` | Son Hibrit ve son Tam AI runlarini karsilastir |
| GET | `/api/assignments/{id}/pairs` | Supheli cift listesi |
| GET | `/api/pairs/{id}` | Cift detayi + tam metin |
| PATCH | `/api/pairs/{id}` | reviewed/flagged guncelle |
| GET | `/api/settings` | Ayarlari oku (key'ler maskeli) |
| PUT | `/api/settings` | Ayarlari guncelle |
| POST | `/api/settings/test-llm` | OpenRouter baglanti testi |
| POST | `/api/settings/test-embedding` | Yerel embedding modeli testi |

---

## Gelistirme

```powershell
# Test
uv run pytest

# Lint
uv run ruff check backend tests

# Frontend build (static export → backend/static/)
npm --prefix frontend run build

# Frontend hot-reload (gelistirme modu)
npm --prefix frontend run dev        # port 3000
# Backend ayri terminalde:
uv run python -m backend.main --dev   # port 8000
```

## Eval / Benchmark

```powershell
uv run python -m backend.eval.benchmark
uv run python -m backend.eval.benchmark --json
uv run python -m backend.eval.benchmark --threshold 0.15
```

Benchmark, `ornek-odevler/` veri setindeki ground truth ciftleri ile MinHash tahminlerini karsilastirir. Embedding ve LLM katmanlari uygulamada calisir; benchmark iskeleti ileride ablation tablosu icin genisletilebilir.

## Bilinen Sinirlar

- **Direkt kopya / cok yakin kopya:** MinHash ile iyi tespit edilir
- **Paraphrase:** Embedding/LLM ile aday olarak yakalanir; ilk calistirmada model indirir
- **LLM degerlendirmesi:** OpenRouter API key girilirse calisir, aksi halde atlanir
- **Taranmis PDF/OCR:** Desteklenmez

## Sonraki Adimlar

1. Daha genis ground truth veri seti ile eval kapsamını buyutme
2. Embedding/LLM ablation sonuclarini benchmark raporuna ekleme
3. Compare view'da passage navigasyonu
4. OCR destegi
