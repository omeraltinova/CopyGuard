# Kopya Tespit

Turkce ogrenci odevleri icin gelistirilmis, **local-first** calisan kopya/intihal tespit uygulamasi.

## Hizli Baslangic

```powershell
# 1. Bagimliliklari yukle
uv sync
npm --prefix frontend install

# 2. Frontend'i build et
npm --prefix frontend run build

# 3. Calistir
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
| **Analiz Pipeline** | Pipeline | Calisiyor | MinHash + LSH aday cift bulma, `similarity_pairs` tablosuna yazma |
| **Status Polling** | API | Calisiyor | `/api/assignments/{id}/status` progress takibi |
| **Web UI** | Frontend | Calisiyor | Dashboard, sidebar, upload, compare, koyu tema, settings modal |
| **Embedding Layer** | AI | **Henuz yok** | sentence-transformers ile `backend/ai/` altinda planlandi |
| **LLM Judge** | AI | **Henuz yok** | LiteLLM ile yapilandirilmis JSON cikti, prompt'lar hazir |
| **Eval / Benchmark** | Eval | **Henuz yok** | Sentetik veri, precision/recall/F1, ablation testleri |
| **OCR / Taranmis PDF** | - | **Kapsam disi** | Gelecek versiyon hedefi |

---

## Ornek Odev Dosyalari

Proje koku altinda `ornek-odevler/` klasorunde test icin 3 adet `.docx` dosyasi bulunur:

| Dosya | Ogrenci | Konu | Kopya? |
|-------|---------|------|--------|
| `yapay_zeka_original.docx` | Ahmet Yilmaz | Yapay Zeka ve Guncel Uygulamalari | Orijinal |
| `yapay_zeka_kopya.docx` | Mehmet Demir | Yapay Zeka ve Modern Kullanim Alanlari | **Evet** (paraphrase + direkt kopya) |
| `veri_yapilari.docx` | Ayse Kaya | Veri Yapilari ve Algoritma Analizi | Hayir (farkli konu) |

MinHash skorlari:
- Original ↔ Kopya: **~0.23** (esik > 0.20, tespit edilir)
- Original ↔ Veri Yapilari: **0.00** (tespit edilmez)
- Kopya ↔ Veri Yapilari: **0.00** (tespit edilmez)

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
- Aday ciftleri LSH ile bulur, eslesen pasajlari lokalize eder
- Sonuclari `similarity_pairs` tablosuna yazar (50 pasaja kadar)
- Progress takibi: 0 → 1

### 3. Embedding Layer (Katman 3 — Henuz bagli degil)

**Calismasi icin gerekenler:**
1. `uv sync` (sentence-transformers zaten pyproject.toml'da)
2. Ilk calistirmada ~2 GB model indirir (`intfloat/multilingual-e5-large`)
3. Model `~/.kopya-tespit/models/` altinda cache'lenir

Bu katmanin kod altyapisi (`backend/ai/`) bos. Planlanan:
- Cumle segmentasyonu (Turkce regex)
- `sentence-transformers` ile embedding vektoru uretimi
- N×M cosine similarity matrisi
- `embedding_chunks` tablosuna numpy vektorleri yazma
- Pipeline'a `orchestrator.py` icine entegre etme

### 4. LLM Judge (Katman 4 — Henuz bagli degil)

**Calismasi icin gerekenler:**
1. Bir LLM saglayicisinda API key (OpenRouter, OpenAI, Anthropic, Ollama...)
2. Settings panelinden model ve API key girilmesi
3. LiteLLM'in provider abstraction kullanmasi (tek arayuz, 100+ saglayici)

Planlanan:
- `backend/ai/llm_judge.py` — LiteLLM ile yapilandirilmis JSON cikti
- `backend/ai/prompts.py` — Turkce prompt sablonlari
- Her supheli cift icin tek cagri: MinHash + embedding skorlariyla birlikte
- Kategori: `kelime_kopya` / `paraphrase` / `ortak_kaynak` / `rastlanti`
- Anonimlestirme: prompt'a ogrenci adi/numarasi gonderilmez

### 5. Veritabani ve Veri Yolu

```
~/.kopya-tespit/
├── app.db          # SQLite veritabani (6 tablo)
├── config.json     # API key, threshold ayarlari (default olusturulur)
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
4. **Analizi baslat:** En az 2 dosya yuklendikten sonra "Analizi baslat" butonu
5. **Sonuclari gor:** "Supheli ciftler" listesinde cikan eslesmeleri incele
6. **Karsilastir:** `Incele` butonuyla iki metni yan yana ac, eslesen pasajlari gor
7. **Isaretle:** `Flag` / `Incelendi` butonlariyla durum guncelle

### Ayarlar

Navbar'daki disli cark simgesinden ayarlar modal'ini ac:
- **LLM Saglayici:** Model adi, API key, max token, temperature
- **Embedding:** Yerel / API modu, model secimi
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
| POST | `/api/assignments/{id}/analyze` | Analiz baslat (arka planda) |
| GET | `/api/assignments/{id}/status` | Analiz durumu + progress |
| GET | `/api/assignments/{id}/pairs` | Supheli cift listesi |
| GET | `/api/pairs/{id}` | Cift detayi + tam metin |
| PATCH | `/api/pairs/{id}` | reviewed/flagged guncelle |
| GET | `/api/settings` | Ayarlari oku (key'ler maskeli) |
| PUT | `/api/settings` | Ayarlari guncelle |
| POST | `/api/settings/test-llm` | LLM test cagrisi (stub) |
| POST | `/api/settings/test-embedding` | Embedding test cagrisi (stub) |

---

## Gelistirme

```powershell
# Test (16 passed)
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

## Bilinen Sinirlar

- **Direkt kopya / cok yakin kopya:** MinHash ile iyi tespit edilir
- **Paraphrase:** Embedding katmani baglaninca calisacak
- **LLM degerlendirmesi:** LLM judge baglaninca calisacak
- **Taranmis PDF/OCR:** Desteklenmez
- **Eval/Benchmark:** Henuz kodlanmadi

## Sonraki Adimlar

1. `backend/ai/embeddings.py` — sentence-transformers ile embedding uretimi
2. `backend/ai/llm_judge.py` — LiteLLM entegrasyonu
3. Pipeline'a embedding + LLM katmanlarini baglama
4. Settings UI'da test butonlari
5. Eval/benchmark modulu
6. Compare view'da passage navigasyonu
