# Kopya Tespit Sistemi — Proje Planı

> Bu doküman, projenin mimari kararlarını ve uygulama detaylarını içerir. AI kod ajanları için tek doğru kaynak olarak kullanılır.

---

## 1. Proje Özeti

**Ne:** Üniversite hocalarının öğrenci ödevlerini (Türkçe metin) toplu yükleyip kopya/intihal tespiti yapabildiği, **local-first**, açık kaynak bir masaüstü uygulaması.

**Akademik bağlam:** AI dersi proje ödevi. **Klasik (MinHash + TF-IDF) + AI (embedding + LLM)** hibrit yaklaşım; sadece API wrapper değil. Rapor + benchmark + canlı demo birlikte teslim edilir.

**Kullanıcı:** Tek hoca, tek makine. Çoklu kullanıcı / multi-tenant / cloud yok.

**Kapsam:**
- ✅ Direkt kopya (kelime kelime, paragraf yer değiştirmeli)
- ✅ Paraphrase (kelimeler değişmiş, anlam aynı)
- ✅ Kısmi kopya (tek bölüm kopyalanmış, geri kalanı özgün)
- ✅ Teknik terim / ortak referans paylaşımı (TF-IDF)
- ❌ Dil arası çeviri — Faz 2
- ❌ Kod ödevleri — kapsam dışı

---

## 2. Mimari Felsefesi

1. **Local-first:** Öğrenci ödevleri kullanıcının makinesinden dışarı çıkmaz. Sadece anonimleştirilmiş metin parçaları AI sağlayıcılarına gider.
2. **OpenRouter üzerinden LLM:** Tek key ile 100+ model. Embedding her zaman yerel (`sentence-transformers`).
3. **Tek process, tek port:** Frontend Next.js static export → FastAPI servis eder.

---

## 3. Teknoloji Stack'i

| Katman | Teknoloji | Versiyon |
|---|---|---|
| Python | CPython | 3.11+ |
| Paket yönetimi | uv | latest |
| Backend | FastAPI | 0.115+ |
| ORM | SQLAlchemy async | 2.x |
| DB | SQLite + aiosqlite | — |
| MinHash | datasketch | 1.6+ |
| TF-IDF | scikit-learn | latest |
| Doküman parse | python-docx + pymupdf | latest |
| Embedding | sentence-transformers | 3.x |
| LLM | OpenRouter via httpx | — |
| Frontend | Next.js 14+ (App Router, static export) | — |
| Styling | Tailwind CSS | 3.x |
| Tip | TypeScript | 5.x |
| Test | pytest + httpx + pytest-asyncio | — |
| Lint | ruff + eslint | — |

---

## 4. Klasör Yapısı

```
kopya-tespit/
├── pyproject.toml
├── uv.lock
├── README.md
├── PLAN.md
├── .gitignore
├── backend/
│   ├── main.py                  # FastAPI app + static serve + uvicorn
│   ├── config.py                # AppConfig (pydantic-settings), ~/.kopya-tespit yolu
│   ├── api/
│   │   ├── courses.py
│   │   ├── assignments.py       # upload + bölüm tespiti buraya bağlı
│   │   ├── submissions.py
│   │   ├── analysis.py
│   │   ├── pairs.py
│   │   ├── serializers.py       # tfidf_score, section alanları dahil
│   │   └── settings.py
│   ├── core/
│   │   ├── extraction.py
│   │   ├── normalize.py
│   │   ├── shingling.py
│   │   ├── minhash.py
│   │   ├── matcher.py
│   │   ├── sections.py          # detect_sections(), SECTION_PATTERNS, SECTION_ORDER
│   │   └── cli.py
│   ├── ai/
│   │   ├── llm_client.py
│   │   ├── embeddings.py
│   │   ├── semantic_match.py
│   │   ├── llm_judge.py
│   │   └── prompts.py
│   ├── pipeline/
│   │   └── orchestrator.py      # 5 sinyal + LLM orkestrasyon
│   ├── db/
│   │   ├── models.py
│   │   └── session.py           # migrate_schema() ile inline migration
│   └── eval/
│       ├── synthetic.py
│       ├── metrics.py
│       ├── benchmark.py
│       └── README.md
└── frontend/
    ├── app/
    │   ├── layout.tsx
    │   └── page.tsx             # tek sayfa SPA (tüm UI burada)
    └── lib/
        ├── api.ts
        └── utils.ts
```

---

## 5. Veri Modeli

### ER İlişkileri

```
courses (1) ──< (N) assignments (1) ──< (N) submissions ──< (N) embedding_chunks
                        │
                        └──< (N) analysis_runs ──< (N) similarity_pairs
                        └──< (N) similarity_pairs
```

### Güncel SQLAlchemy Şeması (özet, sadece kritik kolonlar)

```python
class Submission(Base):
    id, assignment_id, student_name, filename, file_path
    extracted_text: str
    minhash_signature: bytes | None
    sections_json: str | None          # detect_sections() çıktısı, JSON

class AnalysisRun(Base):
    id, assignment_id
    mode: str                          # "hybrid" | "full_ai"
    status: str                        # "queued" | "running" | "completed" | "failed"
    progress: float
    model: str | None
    settings_snapshot: str | None      # o anki efektif ayarlar
    pair_count: int
    created_at, started_at, completed_at

class SimilarityPair(Base):
    id, assignment_id
    run_id: str | None                 # FK → analysis_runs.id
    submission_a_id, submission_b_id
    minhash_score: float | None
    embedding_score: float | None
    tfidf_score: float | None          # sklearn TF-IDF cosine
    llm_category: str | None           # kelime_kopya | paraphrase | ortak_kaynak | rastlanti
    llm_confidence: float | None
    llm_explanation: str | None
    matched_spans: str | None          # JSON [{a_start, a_end, b_start, b_end, kind}]
    max_section_semantic: float | None # en yüksek bölüm semantic skoru
    max_section_ngram: float | None    # en yüksek bölüm n-gram Jaccard
    max_section_label: str | None      # en yüksek skora sahip bölüm adı
    section_breakdown: str | None      # JSON [{section, semantic, ngram}]
    reviewed: bool
    flagged: bool
```

### Migration Stratejisi

Alembic yerine `migrate_schema()` (session.py içinde). Her kolon için `PRAGMA table_info` ile varlık kontrolü, yoksa `ALTER TABLE ADD COLUMN`. Uygulama başlarken otomatik çalışır.

---

## 6. Tespit Pipeline'ı — Algoritma Detayları

Pipeline `backend/pipeline/orchestrator.py::run_analysis()` tarafından çalıştırılır.

### 6.1 Metin Çıkarımı & Normalizasyon

- `.docx`: python-docx, paragraf + tablo
- `.pdf`: pymupdf, sayfa bazında
- Türkçe normalizasyon: Unicode NFC, İ/ı-aware casefold, noktalama temizleme

### 6.2 Bölüm Tespiti (`core/sections.py`)

Upload sırasında çalışır, `submissions.sections_json`'a yazılır.

5 kanon bölüm: `problem`, `literature`, `results`, `limitations`, `future_work`.

TR + EN başlık regex pattern'leri; rakam/Roma rakamı ön eki opsiyonel (`1. Giriş`, `II. Yöntem` vb.).

### 6.3 MinHash + LSH

- `datasketch.MinHash(num_perm=128)`, k=5 shingle
- Default eşik: **0.15** (önceki 0.30'dan düşürüldü — kısmi kopya yakalamak için)
- LSH threshold: `min(0.20, max(0.05, minhash_threshold))`

### 6.4 Embedding + Semantic Match

- `intfloat/multilingual-e5-large` (~2 GB)
- Cümle segmentasyonu → NxM cosine matrisi
- `embedding_score` = ağırlıklı maksimum; `embedding_chunks` tablosuna kaydedilir
- **Bölüm embedding**: aynı LRU-cached model, bölüm metinleri toplu encode; `section_embs_by_sub` dict'ine yazılır
- `pair_keys`'e ekleme eşiği: `score ≥ llm_trigger_embedding (0.70)` veya `strong_match_count ≥ 3`

### 6.5 Bölüm N-gram

- Tüm çift kombinasyonları için (O(n²), ucuz string op)
- Her paylaşılan bölüm için 5-gram Jaccard
- `section_ngram_pairs`'e ekleme eşiği: `max_ng ≥ 0.25`

### 6.6 TF-IDF Cosine

- `sklearn.TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True, max_df=0.95)`
- Tüm submissionlar için sparse matrix, cosine similarity (O(n²) ama sparse)
- `to_thread` ile event loop'u bloklamaz
- `tfidf_pairs`'e ekleme eşiği: `score ≥ 0.60`

### 6.7 Pair Keys Birleşimi

```python
pair_keys = set(minhash_scores)
          | {k for k,r in semantic_results.items() if r.score >= 0.70 or r.strong_match_count >= 3}
          | section_ngram_pairs
          | tfidf_pairs
```

### 6.8 LLM Tetik Koşulları

```python
minhash ≥ 0.15 OR embedding ≥ 0.70 OR section_ngram ≥ 0.50 OR tfidf ≥ 0.75
```

API key yoksa atlanır. Rate limit (429) → kalan çiftler LLM'siz kaydedilir.

### 6.9 Flagleme

```python
flagged = (
    minhash ≥ minhash_threshold
    OR embedding ≥ llm_trigger_embedding
    OR section_ngram ≥ 0.50
    OR tfidf ≥ 0.75
)
```

### 6.10 Tam AI Modu

Tüm çift kombinasyonları doğrudan OpenRouter'a gönderilir; MinHash/embedding aday filtresi yok. `full_ai_max_chars_per_submission` ile metin kısaltılır. SSE ile ilerleme takibi.

---

## 7. Ayarlar Yapısı

```json
{
  "llm": {
    "provider": "openrouter",
    "model": "anthropic/claude-3.5-haiku",
    "api_key": null,
    "api_base": "https://openrouter.ai/api/v1",
    "max_tokens": 1000,
    "temperature": 0.0,
    "full_ai_max_chars_per_submission": 12000
  },
  "embedding": {
    "mode": "local",
    "local_model": "intfloat/multilingual-e5-large"
  },
  "thresholds": {
    "minhash_jaccard": 0.15,
    "embedding_cosine": 0.85,
    "llm_trigger_minhash": 0.15,
    "llm_trigger_embedding": 0.70,
    "section_ngram": 0.25,
    "tfidf_cosine": 0.60
  }
}
```

Env override'ları (`KOPYA_TESPIT_*` prefix) settings tablosundan önce gelir ve UI'dan değiştirilemez.

---

## 8. REST API Endpoint'leri

| Method | Path | Amaç |
|---|---|---|
| GET | `/api/courses` | Tüm dersler |
| POST | `/api/courses` | Ders oluştur |
| GET | `/api/courses/{id}` | Ders + ödev listesi |
| PATCH | `/api/courses/{id}` | Güncelle |
| DELETE | `/api/courses/{id}` | Sil (cascade) |
| POST | `/api/courses/{id}/assignments` | Ödev oluştur |
| GET | `/api/assignments/{id}` | Ödev + submission listesi |
| PATCH | `/api/assignments/{id}` | Güncelle |
| DELETE | `/api/assignments/{id}` | Sil |
| POST | `/api/assignments/{id}/submissions` | Dosya upload (multipart) |
| DELETE | `/api/submissions/{id}` | Submission sil |
| POST | `/api/assignments/{id}/analyze` | Analiz başlat |
| POST | `/api/assignments/{id}/reset-analysis` | Analizi sıfırla |
| GET | `/api/assignments/{id}/events` | SSE progress |
| GET | `/api/assignments/{id}/status` | Anlık durum |
| GET | `/api/assignments/{id}/runs` | Run geçmişi |
| GET | `/api/assignments/{id}/runs/compare` | Hibrit vs Tam AI karşılaştırma |
| GET | `/api/assignments/{id}/pairs` | Çift listesi (`?run_id=`) |
| GET | `/api/pairs/{id}` | Çift detayı + tam metin |
| PATCH | `/api/pairs/{id}` | reviewed/flagged |
| GET | `/api/settings` | Ayarlar (key maskeli) |
| PUT | `/api/settings` | Kaydet |
| POST | `/api/settings/test-llm` | LLM bağlantı testi |
| POST | `/api/settings/test-embedding` | Embedding testi |

---

## 9. Frontend — Sayfa Yapısı

Tek sayfa SPA (`app/page.tsx`). Tüm state React hooks ile yönetilir.

### Ana Layout

```
Navbar (sticky): brand | breadcrumb | tema/ayarlar/health
Sidebar (lg:sticky): dersler + ödevler listesi
Main (2-kolon grid xl):
  Sol: upload+analiz paneli | şüpheli çiftler paneli
  Sağ: karşılaştırma paneli
```

### Şüpheli Çiftler Paneli

- Her `AnalysisRun` için ayrı accordion item
- Başlık: mod etiketi, durum badge'i, tarih, çift sayısı
- Seçili (genişletilmiş) run içinde: filtre tabları + çift listesi
- Farklı run'a tıklanınca API çağrısı ile o run'ın çiftleri yüklenir
- Her çift kartı: öğrenci adları, skor etiketleri (MinHash/Embed/TF-IDF/Bölüm), LLM kategori, İncele + Flag

### Karşılaştırma Paneli

- Seçili çiftin metinleri yan yana, vurgulu pasajlar
- Başlık: skorlar, LLM açıklaması, İncelendi butonu
- **Büyütme butonu (⤢)**: tam ekran ComparisonModal açar
  - Modal: Escape ile kapanır, daha geniş text box'lar, tam skor detayı

### Settings Modal

- LLM: model, API base, key durumu, max token, temperature, tam AI karakter limiti
- Embedding: yerel model adı
- Eşikler: 6 alan (MinHash, Embedding, LLM tetik x2, Bölüm n-gram, TF-IDF)

### Tip Tanımları (kritik güncellemeler)

```typescript
type Pair = {
  id: string; run_id: string | null;
  submission_a_name: string; submission_b_name: string;
  minhash_score: number | null;
  embedding_score: number | null;
  tfidf_score: number | null;              // YENİ
  llm_category: string | null;
  llm_confidence: number | null;
  llm_explanation: string | null;
  matched_spans: Span[];
  max_section_semantic: number | null;     // YENİ
  max_section_ngram: number | null;        // YENİ
  max_section_label: string | null;        // YENİ
  section_breakdown: SectionScore[];       // YENİ
  reviewed: boolean; flagged: boolean;
};

type AppSettings = {
  thresholds: {
    minhash_jaccard: number;
    embedding_cosine: number;
    llm_trigger_minhash: number;
    llm_trigger_embedding: number;
    section_ngram: number;     // YENİ
    tfidf_cosine: number;      // YENİ
  };
  // ...
};
```

---

## 10. Türkçe-Özgü Konular

`tests/core/test_normalize.py`:
1. `İSTANBUL` ↔ `istanbul` (İ/ı handling)
2. `ğ ü ş ı ö ç` korunmalı
3. Unicode NFC: composed vs decomposed eşit
4. Apostroflar: `Türkiye'de` → `türkiye de`

Stemmer YOK (bilerek): `geliyorum` ≠ `geldim`, direkt kopya birebir dizi taşır.

---

## 11. Eval ve Benchmark

### Ablation Tablosu Hedefi

| Konfigürasyon | Precision | Recall | F1 |
|---|---|---|---|
| Sadece MinHash (eşik 0.30) | ? | ? | ? |
| Sadece MinHash (eşik 0.15) | ? | ? | ? |
| MinHash + Embedding | ? | ? | ? |
| MinHash + TF-IDF | ? | ? | ? |
| MinHash + Embedding + Bölüm | ? | ? | ? |
| Full pipeline (5 sinyal + LLM) | ? | ? | ? |

---

## 12. İmplementasyon Fazları — Mevcut Durum

| Faz | Konu | Durum |
|-----|------|-------|
| 0 | Setup, scaffold | ✅ Tamamlandı |
| 1 | Core Engine (MinHash, matcher, CLI) | ✅ Tamamlandı |
| 2 | Database + Settings | ✅ Tamamlandı |
| 3 | Backend API | ✅ Tamamlandı |
| 4 | AI Layer (embedding + LLM) | ✅ Tamamlandı |
| 5 | Pipeline Orchestrator | ✅ Tamamlandı |
| 5a | Bölüm Tespiti (sections.py) | ✅ Tamamlandı |
| 5b | TF-IDF Cosine sinyali | ✅ Tamamlandı |
| 6 | Frontend UI | ✅ Tamamlandı |
| 6a | Run accordion (oturum bazında görünüm) | ✅ Tamamlandı |
| 6b | Karşılaştırma büyütme modali | ✅ Tamamlandı |
| 6c | Ayarlar: section_ngram + tfidf_cosine eşikleri | ✅ Tamamlandı |
| 7 | Eval / Benchmark | 🔄 Kısmen — ablation tablosu eksik |
| 8 | Polish (demo, README screenshot) | ⬜ Bekliyor |

---

## 13. Davranış Kuralları (Ajan İçin)

1. Plan dışı kütüphane eklenirse gerekçe belirtilir.
2. Her core/ai modülü için en az 1 unit test.
3. UI metinleri, hata mesajları, loglar Türkçe; kod/docstring/commit İngilizce.
4. SQLAlchemy 2.x: `Mapped[...]` + `mapped_column()`, legacy `Column()` yok.
5. Async-first: tüm IO async; senkron sadece CPU-bound.
6. Faz completion kriteri sağlanmadan sonraki faza geçilmez.

---

**Plan sonu.** Faruk değişiklik isterse önce plan güncellenir, sonra ajan uygular.
