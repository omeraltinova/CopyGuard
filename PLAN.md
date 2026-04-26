# Kopya Tespit Sistemi — Proje Planı

> Bu doküman, projeyi sıfırdan kurması için bir **AI kod ajanına** yönelik yazılmıştır. Ajan, bu plandaki kararları tek doğru kabul eder ve fazları sırayla uygular. Her kararın **gerekçesi** belirtilmiştir; ajan çelişkili bir durumla karşılaştığında gerekçeye göre tutarlı seçim yapmalıdır.

---

## 1. Proje Özeti

**Ne:** Üniversite hocalarının öğrenci ödevlerini (Türkçe metin) toplu yükleyip kopya/intihal tespiti yapabildiği, **local-first**, açık kaynak bir masaüstü uygulaması.

**Akademik bağlam:** Bu proje bir **AI dersi proje ödevi** olarak teslim edilecek. Bu nedenle **klasik (MinHash) + AI (embedding + LLM)** hibrit yaklaşım vardır; sadece API'ye prompt yollayan bir wrapper değildir. Rapor + benchmark + canlı demo birlikte teslim edilir.

**Kullanıcı:** Tek hoca, tek makine. Çoklu kullanıcı / multi-tenant / cloud yok. Hoca kendi makinesinde çalıştırır, kendi API anahtarını sağlar.

**Kapsam:**
- ✅ Direkt kopya (kelime kelime, paragraf yer değiştirmeli)
- ✅ Paraphrase (kelimeler değişmiş, anlam aynı)
- ❌ Dil arası çeviri (Türkçe ↔ İngilizce kopya) — Faz 2
- ❌ Kod ödevleri — kapsam dışı
- ❌ Görsel/şekil benzerliği — kapsam dışı

**Desteklenen formatlar:** `.docx` ve `.pdf`. Diğer formatlar reddedilir, açıkça hata mesajı döner.

---

## 2. Mimari Felsefesi

Üç temel ilke:

1. **Local-first:** Öğrenci ödevleri kullanıcının makinesinden dışarı çıkmaz. Sadece **anonimleştirilmiş metin parçaları** (öğrenci adı/numarası olmadan) AI sağlayıcılarına gider, o da hoca onayıyla. Bu KVKK uyumu ve etik açıdan belirleyici.
2. **OpenRouter üzerinden LLM:** OpenRouter, tek API key ile 100+ modeli OpenAI uyumlu chat-completions arayüzünden sunar. Hoca settings'ten model adını değiştirerek (örn. `anthropic/claude-3.5-haiku`, `openai/gpt-4o-mini`, `google/gemini-flash-1.5`) sağlayıcı değiştirebilir. Embedding ise her zaman yerel (`sentence-transformers`) kalır; OpenRouter embedding sunmaz.
3. **Tek process, tek port:** Frontend Next.js olarak build edilir, FastAPI tarafından static dosya olarak servis edilir. Kullanıcı `python -m backend.main` çalıştırır, tarayıcısında `localhost:8000` açılır. Ayrı dev server, CORS, port çatışması yok.

---

## 3. Teknoloji Stack'i

| Katman | Teknoloji | Versiyon | Gerekçe |
|---|---|---|---|
| Python | CPython | 3.11+ | sentence-transformers ve modern type hint desteği için |
| Paket yönetimi | **uv** | latest | pip+venv'den 10–100× hızlı, lock dosyası deterministik |
| Backend framework | **FastAPI** | 0.115+ | Async-first, OpenAPI auto-gen, pydantic ile tip güvenliği |
| ORM | **SQLAlchemy** | 2.x (async) | aiosqlite ile birlikte; SQLite için yeterli, PG'ye geçiş kolay |
| DB | **SQLite** | (built-in) | Local single-user için ideal; PG kurulumu kullanıcıya yük |
| Async DB driver | aiosqlite | latest | SQLAlchemy async desteği için |
| MinHash/LSH | **datasketch** | 1.6+ | Olgun kütüphane; sıfırdan yazmak gereksiz |
| Doküman parse | python-docx + **pymupdf** | latest | docx için python-docx, PDF için pymupdf (hızlı) |
| Embedding (yerel) | **sentence-transformers** | 3.x | HuggingFace modelleri için standart |
| LLM API | **OpenRouter** (httpx ile çağrı) | n/a | OpenAI uyumlu chat-completions; tek key ile 100+ model |
| Frontend | **Next.js** | 14+ (App Router) | Static export desteği; SPA olarak çalışır |
| Styling | **Tailwind CSS** | 3.x | Utility-first, hızlı prototipleme |
| UI components | **shadcn/ui** | latest | Erişilebilir, kopyalanan component'ler (vendor lock-in yok) |
| Tip kontrolü (FE) | TypeScript | 5.x | Tip güvenliği |
| Testing (BE) | pytest + httpx + pytest-asyncio | latest | Async endpoint testi için httpx.AsyncClient |
| Lint/format | **ruff** + **black** + eslint + prettier | latest | Hızlı, modern |

**Reddedilen alternatifler ve sebepleri:**
- Electron → bundle çok büyük (~150 MB), Faruk'un Python+JS stack'iyle uyumsuz
- Streamlit/Gradio → custom UI esnekliği yetersiz; profesyonel görünümlü tool için yetersiz
- PostgreSQL → local-first için aşırı; kullanıcının PG kurması beklenemez
- pgvector / FAISS / sqlite-vec → bu ölçekte gereksiz; brute-force cosine yeterli (aşağıda detayı var)
- Celery / RQ → Redis dependency gerekir; FastAPI BackgroundTasks MVP için yeterli
- Polars / pandas → veri işleme dataframe gerektirmiyor; standart Python list/dict ile çözülüyor

---

## 4. Klasör Yapısı

```
kopya-tespit/                    # proje kökü (ad değişebilir)
├── pyproject.toml               # uv + Python deps
├── uv.lock
├── README.md                    # nasıl kurulur, nasıl çalıştırılır
├── PLAN.md                      # bu doküman
├── .gitignore
├── .python-version              # 3.11
├── backend/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app + static serve + uvicorn launcher
│   ├── config.py                # AppConfig (pydantic-settings), ~/.kopya-tespit yolu
│   ├── api/
│   │   ├── __init__.py
│   │   ├── courses.py
│   │   ├── assignments.py
│   │   ├── submissions.py       # upload endpoint'i burada
│   │   ├── analysis.py          # analyze trigger + status
│   │   ├── pairs.py             # similarity pair detail + review
│   │   └── settings.py
│   ├── core/                    # Katman 1: klasik IR (AI yok)
│   │   ├── __init__.py
│   │   ├── extraction.py        # docx/pdf → düz metin
│   │   ├── normalize.py         # Türkçe-aware unicode normalize
│   │   ├── shingling.py         # k-gram üretimi
│   │   ├── minhash.py           # datasketch wrapper
│   │   ├── matcher.py           # eşleşen pasajların karakter offset'leri
│   │   └── cli.py               # standalone CLI: bir klasördeki dosyaları analiz et
│   ├── ai/                      # Katman 2 ve 3
│   │   ├── __init__.py
│   │   ├── llm_client.py        # OpenRouter chat-completions (httpx, settings'ten okur)
│   │   ├── embeddings.py        # cümle embedding'i (yerel sentence-transformers)
│   │   ├── semantic_match.py    # cümle çiftleri için cosine similarity
│   │   ├── llm_judge.py         # OpenRouter ile yapılandırılmış JSON çıktı
│   │   └── prompts.py           # prompt template'leri (Türkçe)
│   ├── pipeline/
│   │   ├── __init__.py
│   │   └── orchestrator.py      # 3 katmanı orkestre eden ana akış
│   ├── db/
│   │   ├── __init__.py
│   │   ├── models.py            # SQLAlchemy modeller
│   │   ├── session.py           # async engine + session factory
│   │   └── migrations/          # alembic dosyaları
│   ├── eval/                    # AI dersi raporu için
│   │   ├── __init__.py
│   │   ├── synthetic.py         # sentetik kopya üretici
│   │   ├── metrics.py           # precision/recall/F1
│   │   ├── benchmark.py         # ablation runner
│   │   └── README.md            # eval nasıl çalıştırılır
│   └── static/                  # Next.js export çıktısı (gitignore)
├── frontend/
│   ├── package.json
│   ├── next.config.js           # output: 'export' modu
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   ├── components.json          # shadcn/ui config
│   └── app/
│       ├── layout.tsx
│       ├── page.tsx             # dashboard (ders listesi)
│       ├── courses/
│       │   └── [courseId]/
│       │       └── page.tsx     # ders detayı + ödev listesi
│       ├── assignments/
│       │   └── [assignmentId]/
│       │       └── page.tsx     # ödev detayı + upload + sonuç listesi
│       ├── compare/
│       │   └── [pairId]/
│       │       └── page.tsx     # yan yana diff view
│       └── settings/
│           └── page.tsx         # AI provider, key, threshold
└── tests/
    ├── conftest.py
    ├── core/
    │   ├── test_normalize.py
    │   ├── test_shingling.py
    │   ├── test_minhash.py
    │   └── test_matcher.py
    ├── ai/
    │   ├── test_embeddings.py
    │   └── test_llm_judge.py
    ├── api/
    │   └── test_endpoints.py
    └── data/                    # test fixture dosyaları
        ├── sample.docx
        ├── sample.pdf
        └── plagiarism_pairs/    # bilinen kopya çiftleri (eval için)
```

**Kullanıcı verisi yolu (kod dışında):**
```
~/.kopya-tespit/
├── config.json                  # model, threshold ve UI ayarları; API key içermez
├── app.db                       # SQLite veritabanı
├── uploads/
│   └── {assignment_id}/
│       └── {submission_id}_{original_filename}
└── models/                      # indirilen embedding modelleri (HuggingFace cache)
```

**Sebep:** Kod güncellendiğinde kullanıcı verisi kaybolmasın, repo'ya yanlışlıkla student data commit edilmesin.

---

## 5. Veri Modeli

### ER ilişkileri

```
courses (1) ──< (N) assignments (1) ──< (N) submissions
                                            │
                                            └─< (N) embedding_chunks

assignments (1) ──< (N) similarity_pairs >── (1) submissions ×2
```

### SQLAlchemy şeması (özet)

```python
class Course(Base):
    __tablename__ = "courses"
    id: Mapped[str] = mapped_column(primary_key=True)  # uuid4
    name: Mapped[str]
    instructor_name: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    assignments: Mapped[list["Assignment"]] = relationship(back_populates="course", cascade="all, delete-orphan")

class Assignment(Base):
    __tablename__ = "assignments"
    id: Mapped[str] = mapped_column(primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id"))
    title: Mapped[str]
    description: Mapped[str | None]
    status: Mapped[str]  # "draft" | "analyzing" | "completed" | "failed"
    progress: Mapped[float] = mapped_column(default=0.0)  # 0-1
    created_at: Mapped[datetime]
    analyzed_at: Mapped[datetime | None]
    course: Mapped["Course"] = relationship(back_populates="assignments")
    submissions: Mapped[list["Submission"]] = relationship(back_populates="assignment", cascade="all, delete-orphan")

class Submission(Base):
    __tablename__ = "submissions"
    id: Mapped[str] = mapped_column(primary_key=True)
    assignment_id: Mapped[str] = mapped_column(ForeignKey("assignments.id"))
    student_name: Mapped[str]
    filename: Mapped[str]
    file_path: Mapped[str]              # ~/.kopya-tespit/uploads/{aid}/{sid}_{name}
    extracted_text: Mapped[str]         # normalize edilmemiş ham metin
    minhash_signature: Mapped[bytes | None]  # datasketch.MinHash.serialize()
    uploaded_at: Mapped[datetime]
    assignment: Mapped["Assignment"] = relationship(back_populates="submissions")
    chunks: Mapped[list["EmbeddingChunk"]] = relationship(back_populates="submission", cascade="all, delete-orphan")

class EmbeddingChunk(Base):
    __tablename__ = "embedding_chunks"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    submission_id: Mapped[str] = mapped_column(ForeignKey("submissions.id"))
    sentence_index: Mapped[int]
    sentence_text: Mapped[str]
    char_start: Mapped[int]              # ham metindeki başlangıç offset'i
    char_end: Mapped[int]
    embedding: Mapped[bytes]             # numpy array, np.save -> bytes
    submission: Mapped["Submission"] = relationship(back_populates="chunks")

class SimilarityPair(Base):
    __tablename__ = "similarity_pairs"
    id: Mapped[str] = mapped_column(primary_key=True)
    assignment_id: Mapped[str] = mapped_column(ForeignKey("assignments.id"))
    submission_a_id: Mapped[str] = mapped_column(ForeignKey("submissions.id"))
    submission_b_id: Mapped[str] = mapped_column(ForeignKey("submissions.id"))
    minhash_score: Mapped[float | None]    # Jaccard, 0-1
    embedding_score: Mapped[float | None]  # max cosine, 0-1
    llm_category: Mapped[str | None]       # "kelime_kopya" | "paraphrase" | "ortak_kaynak" | "rastlanti"
    llm_confidence: Mapped[float | None]
    llm_explanation: Mapped[str | None]
    matched_spans: Mapped[str | None]      # JSON: [{a_start, a_end, b_start, b_end, kind}]
    reviewed: Mapped[bool] = mapped_column(default=False)
    flagged: Mapped[bool] = mapped_column(default=False)

class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str]   # JSON string
```

**Index'ler:**
- `assignments(course_id)`
- `submissions(assignment_id)`
- `embedding_chunks(submission_id)`
- `similarity_pairs(assignment_id, minhash_score DESC, embedding_score DESC)`

---

## 6. Tespit Pipeline'ı — Algoritma Detayları

Pipeline `backend/pipeline/orchestrator.py` içindeki `run_analysis(assignment_id: str)` fonksiyonu tarafından çalıştırılır. Aşağıdaki sıra **kesindir**.

### 6.1 Metin Çıkarımı (`backend/core/extraction.py`)

- **`.docx`**: `python-docx` ile paragraflar tek tek alınır. Tablolar düz metne çevrilir (hücreler space ile ayrılır). Başlık/altbaşlık dahil edilir.
- **`.pdf`**: `pymupdf` (`fitz`) ile sayfa sayfa metin çıkarılır. `page.get_text("text")` kullanılır.
- **OCR YOK** — taranmış PDF'ler için: `extracted_text` boş veya 100 karakterden kısaysa submission `failed_extraction=true` ile işaretlenir; analiz dışında bırakılır, UI'da kullanıcıya bildirilir.

**Çıktı:** Tek bir `str` (ham, hiç dokunulmamış metin).

### 6.2 Türkçe Normalizasyon (`backend/core/normalize.py`)

Adımlar (sırayla):
1. **Unicode NFC**: `unicodedata.normalize("NFC", text)` — farklı sistemlerden gelen karakterlerin standardize edilmesi.
2. **Casefold**: `text.casefold()` — `lower()` **kullanılmaz** (Türkçe İ/ı bug'ı). Test case: `"İSTANBUL".lower()` ≠ `"istanbul"` ama `"İSTANBUL".casefold() == "i̇stanbul"` (yine sorunlu) → **özel handling**: önce `text.replace("İ", "i").replace("I", "ı").lower()` ile Türkçe-aware lowercasing yapılır, sonra casefold.
3. **Noktalama temizliği**: regex `[^\w\s]` boşlukla değiştirilir. Türkçe karakterler korunur (`\w` Unicode flag ile).
4. **Whitespace collapse**: birden fazla boşluk → tek boşluk; trim.

**Stemming/lemmatization YOK** — direkt kopya tespitinde "geliyor" ile "geldi" farklı olmalı.

**Saklanan iki versiyon:** `extracted_text` (ham), `normalized_text` (normalize edilmiş). MinHash normalize üzerinden, embedding ham cümleler üzerinden çalışır (modeller kendi tokenizer'ını kullanır).

### 6.3 Katman 1: MinHash + LSH (`backend/core/{shingling,minhash}.py`)

**Shingling:**
- `k=5` kelimelik kayan pencere
- Kelimeler whitespace ile ayrılır (normalize sonrası)
- 5'ten kısa metinler için fallback: tüm metni tek shingle yap

**MinHash:**
- `datasketch.MinHash(num_perm=128)`
- Her shingle `update(shingle.encode("utf-8"))` ile eklenir
- Submission yüklendiğinde hesaplanıp `submissions.minhash_signature` kolonuna serialize edilir (`m.serialize()` → bytes)

**LSH:**
- `datasketch.MinHashLSH(threshold=0.5, num_perm=128)` (band/row otomatik)
- Analiz başlangıcında o assignment'taki tüm submission'lar LSH'a yüklenir
- Her submission için `lsh.query(m)` ile aday komşu listesi alınır
- Tüm çiftler için **gerçek Jaccard** (`m1.jaccard(m2)`) hesaplanır

**Threshold (settings'ten konfigüre edilebilir):**
- Default: 0.3 (aday listesi için), pair olarak kaydetmek için: 0.2 (düşük tutup AI katmanlarına bırakırız)

**Eşleşen pasaj lokalizasyonu (`backend/core/matcher.py`):**
- MinHash sadece skoru verir; **hangi pasajların eşleştiğini** verme.
- İki submission arasında ortak shingle'lar bulunur, normalize edilmiş metinde karakter offset'leri tespit edilir.
- Ham metne **yaklaşık eşleştirme** ile back-mapping yapılır (normalize sırasında karakter sayıları değiştiğinden):
  - Strateji: Her shingle için normalize text'te bulunduğu konumu, ham text'e SequenceMatcher ile geri eşle.
  - Sonuç: `[{a_start, a_end, b_start, b_end, kind: "exact"}]` listesi → `similarity_pairs.matched_spans`

### 6.4 Katman 2: Embedding Tabanlı Semantik Eşleşme (`backend/ai/{embeddings,semantic_match}.py`)

**Cümle segmentasyonu:**
- Türkçe için **basit yaklaşım**: regex ile `[.!?]\s+` üzerinden ayır + minimum 5 kelimelik cümleler.
- (İyileştirme alanı: `tr_stanza` veya `spaCy` Türkçe model. Faz 1.5'e bırakıldı.)

**Embedding üretimi:**
- **Default (yerel):** `intfloat/multilingual-e5-large` via `sentence-transformers`. İlk çalıştırmada ~2 GB indirir, `~/.kopya-tespit/models/` cache'lenir.
- **Alternatif (yerel, daha küçük):** `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` (~470 MB)
- **API alternatifi:** OpenRouter embedding sunmadığı için bu projede embedding her zaman yereldir. İleride OpenAI embedding API gibi ek bir kanal istenirse bağımsız bir client eklenir; OpenRouter LLM bağımlılığı bundan etkilenmez.
- **Kritik:** `multilingual-e5-large` modeli için input prefix'i gerekli: cümleler `"query: " + cumle` ya da `"passage: " + cumle` olarak verilir. `embeddings.py` bunu otomatik halletmeli.

**Saklama:**
- Her cümle → 1024-d vektör (e5-large için). `np.float32` olarak `np.save` → bytes → `embedding_chunks.embedding` kolonu.
- Submission yüklendiğinde hesaplanıp DB'ye yazılır.

**Eşleşme:**
- İki submission'ın cümleleri arası NxM cosine similarity matrisi.
- **Sadece MinHash + embedding ile aday olarak işaretlenmiş çiftler** için hesaplanır (tüm çiftler için değil — performans).
- **Ek mantık:** İki submission arasında en az 3 cümle çifti `cosine ≥ 0.85` ise paraphrase adayı.
- `embedding_score` = matristeki maksimum cosine değeri.
- Eşleşen cümle çiftleri `matched_spans` listesine `kind: "semantic"` olarak eklenir.

**Vektör DB GEREKMİYOR:** Bir assignment'ta tipik olarak 30-200 submission, her biri 30-100 cümle. Çift sayısı NxM = ~10.000 brute-force karşılaştırması, milisaniyeler. FAISS/pgvector overengineering olur.

### 6.5 Aday Çift Birleştirme (`backend/pipeline/orchestrator.py`)

- Layer 1'den gelen aday çiftler ∪ Layer 2'den gelen aday çiftler → tek liste, deduplike.
- Her çift için her iki skor da kaydedilir (biri null olabilir → o katman aday olarak vermemiş demektir).
- LLM analizine gidecek çiftler için filtre: `minhash_score ≥ 0.3 OR embedding_score ≥ 0.7` (settings).

### 6.6 Katman 3: LLM Hakem (`backend/ai/llm_judge.py`)

**Çağrı yapısı:**
- OpenRouter `POST {api_base}/chat/completions` endpoint'ine `httpx.AsyncClient` ile istek atılır. Settings'teki `model` (örn. `anthropic/claude-3.5-haiku`) doğrudan payload'a yazılır.
- **Yapılandırılmış JSON çıktı** zorunlu: payload'a `response_format={"type": "json_object"}` eklenir; modeller bunu desteklemiyorsa prompt JSON şemasını da içerir.
- **Türkçe prompt** (template `prompts.py` içinde, aşağıda örnek).
- Her çift için **tek çağrı**, hem MinHash hem embedding skorlarıyla birlikte gönderilir.
- Anonimleştirme: prompt'a öğrenci adı/numarası **gönderilmez**, sadece "Submission A" ve "Submission B" ve metin parçaları.

**Prompt iskeleti (`prompts.py`):**

```python
JUDGE_SYSTEM = """Sen akademik intihal tespitinde uzman bir hakemsin.
Sana iki ödevden alınmış metin parçaları verilecek. Bu iki metni karşılaştırıp
aşağıdaki kategorilerden birine sınıflandır:

- "kelime_kopya": birebir veya çok yakın kelime kopyalaması var
- "paraphrase": kelimeler farklı ama cümle yapısı/anlam aynı, kasıtlı yeniden yazma izlenimi
- "ortak_kaynak": her iki metin de aynı kaynaktan (ders kitabı, vikipedi vb.) alıntılamış olabilir
- "rastlanti": benzerlik tesadüfi, ortak konu nedeniyle

Çıktını mutlaka geçerli JSON olarak ver:
{
  "kategori": "<yukarıdaki dört değerden biri>",
  "guven": <0.0 ile 1.0 arasında ondalık>,
  "aciklama": "<bir-iki cümle Türkçe gerekçe>"
}"""

JUDGE_USER_TEMPLATE = """MinHash benzerliği: {minhash_score:.2f}
Embedding benzerliği: {embedding_score:.2f}

--- Submission A ---
{text_a}

--- Submission B ---
{text_b}

--- Eşleşen pasajlar (varsa) ---
{matched_excerpts}
"""
```

**Hata yönetimi:**
- LLM hata verirse veya invalid JSON dönerse: pair'in `llm_*` alanları null bırakılır, UI "AI analizi yapılamadı" der ama MinHash/embedding skorları gösterilir.
- Rate limit (HTTP 429) ve timeout için 3× retry, exponential backoff (`httpx` üzerinde elle yazılan basit backoff loop'u).

**Pasaj uzunluğu:** Submission'lar uzun olabilir. Sadece `matched_spans`'tan ±200 karakter context alınıp gönderilir, full text değil. Token tasarrufu + odaklı analiz.

---

## 7. AI Sağlayıcı Konfigürasyonu

`backend/ai/llm_client.py` OpenRouter'a chat-completions çağrısı yapan ince bir `httpx.AsyncClient` sarıcısıdır; ayarları settings tablosundan okur. Modeller doğrudan OpenRouter slug'ı olarak yazılır (örn. `anthropic/claude-3.5-haiku`, `openai/gpt-4o-mini`).

**Settings yapısı (settings tablosunda JSON value'lar):**

```json
{
  "llm": {
    "provider": "openrouter",
    "model": "anthropic/claude-3.5-haiku",
    "api_key": null,
    "api_base": "https://openrouter.ai/api/v1",
    "max_tokens": 1000,
    "temperature": 0.0
  },
  "embedding": {
    "mode": "local",
    "local_model": "intfloat/multilingual-e5-large"
  },
  "thresholds": {
    "minhash_jaccard": 0.3,
    "embedding_cosine": 0.85,
    "llm_trigger_minhash": 0.3,
    "llm_trigger_embedding": 0.7
  }
}
```

**API key güvenliği:** OpenRouter key'i settings/config JSON'a yazılmaz. Kullanıcı proje kökündeki `.env` dosyasına `KOPYA_TESPIT_OPENROUTER_API_KEY=...` girer; `.env` `.gitignore` içindedir. API ve UI sadece key'in var/yok durumunu gösterir.

---

## 8. REST API Endpoint'leri

Tüm endpoint'ler `/api/*` altında. JSON request/response (multipart sadece upload için).

| Method | Path | Amaç |
|---|---|---|
| GET | `/api/courses` | Tüm dersleri listele |
| POST | `/api/courses` | Ders oluştur |
| GET | `/api/courses/{course_id}` | Ders + ödev listesi |
| PATCH | `/api/courses/{course_id}` | Ders bilgilerini güncelle |
| DELETE | `/api/courses/{course_id}` | Ders sil (cascade) |
| POST | `/api/courses/{course_id}/assignments` | Ödev oluştur |
| GET | `/api/assignments/{id}` | Ödev + submission listesi |
| DELETE | `/api/assignments/{id}` | Ödev sil |
| POST | `/api/assignments/{id}/submissions` | Tek/çoklu dosya upload (multipart) |
| DELETE | `/api/submissions/{id}` | Submission sil |
| POST | `/api/assignments/{id}/analyze` | Analizi başlat (BackgroundTask) |
| GET | `/api/assignments/{id}/status` | Analiz durumu (polling için) |
| GET | `/api/assignments/{id}/pairs` | Şüpheli çift listesi (filter+sort param'ları) |
| GET | `/api/pairs/{pair_id}` | Pair detayı + diff bilgisi |
| PATCH | `/api/pairs/{pair_id}` | reviewed/flagged toggle |
| GET | `/api/settings` | Ayarları getir (API key'ler maskeli) |
| PUT | `/api/settings` | Ayarları güncelle |
| POST | `/api/settings/test-llm` | Mevcut LLM ayarıyla test çağrısı yap |
| POST | `/api/settings/test-embedding` | Embedding ayarını test et |

**Static serve:** `/` ve `/_next/*` ve diğer Next.js export çıktıları FastAPI tarafından `backend/static/` altından servis edilir. SPA fallback: bilinmeyen path'ler `index.html`'e döner.

---

## 9. Frontend Sayfaları

### 9.1 Dashboard (`/`)
- Ders kartları
- "Yeni ders" butonu
- Her ders kartında: ödev sayısı, son aktivite

### 9.2 Ders Detayı (`/courses/[courseId]`)
- Ders adı (düzenlenebilir)
- Ödev listesi tablosu: başlık, durum, submission sayısı, oluşturma tarihi
- "Yeni ödev" butonu

### 9.3 Ödev Detayı (`/assignments/[assignmentId]`)
- **Sol panel:** Submission listesi (drag-drop upload alanı, tek tek silme)
- **Sağ panel:**
  - "Analizi başlat" butonu (status'a göre disabled/loading)
  - Analiz tamamlandığında: şüpheli çift listesi, sortable (skor, tarih, kategori), filterable (eşik, kategori)
  - Her satır → "İncele" butonu → Compare sayfasına git

### 9.4 Compare View (`/compare/[pairId]`) — **EN KRİTİK SAYFA**
- İki kolonda yan yana submission text'leri
- Eşleşen pasajlar **renkli vurgulanmış** (farklı renk: exact match vs. semantic match)
- Üst bilgi paneli: MinHash skoru, embedding skoru, LLM kategori + güven + açıklama
- Alt: "Onayla → kopya", "Reddet → temiz", "Manuel inceleme gerekli"
- Klavye kısayolları: J/K çiftler arası geçiş, F flag, R reviewed

**Vurgulama kütüphanesi:** Önerilen `react-diff-viewer-continued` veya custom span-based renderer. `matched_spans` JSON'dan offset'lere göre `<mark>` tag'leri.

### 9.5 Settings (`/settings`)
- AI Provider grubu: model dropdown (preset listesi + custom), API key input (password tipi), test butonu
- Embedding grubu: yerel/API toggle, model adı, test
- Threshold grubu: 4 slider, "varsayılana dön" butonu
- Save → `PUT /api/settings`

---

## 10. Türkçe-Özgü Konular (Test Et!)

Bu konular için `tests/core/test_normalize.py` mutlaka olmalı:

1. **Büyük/küçük harf:** `İSTANBUL` ↔ `istanbul`, `IRAK` ↔ `ırak`
2. **Özel karakterler:** `ğ ü ş ı ö ç` korunmalı
3. **Unicode formları:** Composed `é` (U+00E9) vs. decomposed `é` (U+0065 + U+0301) — NFC sonrası eşit olmalı
4. **Apostroflar:** `Türkiye'de` → `türkiye de` (apostrof noktalama olarak temizlenir)
5. **Sayılar:** `2024'te` → `2024 te` (apostrof temizlenir, sayı kalır)

**Stemmer YOK** uyarısı: bilerek atılmış. "geliyorum" ile "geldim" eşit sayılmaz; bu doğru çünkü öğrenci direkt kopyalıyorsa fiil çekimine dokunmaz.

---

## 11. Eval ve Benchmark (`backend/eval/`)

**AI dersi raporunun en güçlü kısmı bu.**

### 11.1 Sentetik Veri Üretimi (`synthetic.py`)

Wikipedia veya açık ders notlarından 50 farklı paragraf alınır (seed corpus). Bunlardan:

- **20 temiz** ödev (her biri farklı seed, doğal yazım)
- **15 kelime kopyası** (seed paragraf %90+ verbatim, küçük kelime değişiklikleri)
- **10 paraphrase** (seed paragraf yeniden yazılmış — LLM ile üretilebilir veya manuel)
- **5 çeviri kopya** (İngilizce kaynaktan Türkçe'ye çevrilmiş — Faz 2 testi için)

Her ödevin "ground truth label" listesi `eval/data/ground_truth.json` içinde.

### 11.2 Metrikler (`metrics.py`)

- **Pair-level**: precision, recall, F1
- **Per-category accuracy**: confusion matrix (predicted vs. actual)
- **Runtime**: her katmanın ortalama süresi (ms / submission)

### 11.3 Ablation (`benchmark.py`)

Sırayla çalıştır, her seferinde sonuçları kaydet:

| Konfigürasyon | precision | recall | F1 | süre |
|---|---|---|---|---|
| Sadece Layer 1 (MinHash) | ? | ? | ? | ? |
| Sadece Layer 2 (Embedding) | ? | ? | ? | ? |
| Layer 1 + 2 (LLM yok) | ? | ? | ? | ? |
| Layer 1 + 2 + 3 (full pipeline) | ? | ? | ? | ? |

**CLI:** `uv run python -m backend.eval.benchmark --config full > results.md`

### 11.4 Threshold Tuning

`benchmark.py` farklı eşiklerle çalıştırılır, ROC eğrisi çizilir (matplotlib + sonuç PNG dosyası). Bu da rapora görsel olarak girer.

---

## 12. İmplementasyon Fazları

Ajan bu sırayı takip eder. Her fazın **acceptance criteria**'sı belirtilmiştir.

### Faz 0 — Setup (1 oturum)
- [ ] `git init`, `.gitignore`, `README.md` (kurulum talimatları için boş template)
- [ ] `pyproject.toml` (uv ile, tüm Python deps listelendi)
- [ ] `frontend/` Next.js scaffold (`npx create-next-app@latest --ts --tailwind --app`)
- [ ] `next.config.js`'e `output: 'export'`, `distDir: '../backend/static'`
- [ ] shadcn/ui init: `npx shadcn-ui@latest init`
- [ ] `backend/main.py`: FastAPI app + StaticFiles mount, "Hello" endpoint
- [ ] Build script: `npm run build` (frontend'de) → backend/static doluyor
- [ ] Run script: `uv run python -m backend.main` → localhost:8000'de Next.js sayfası geliyor

**AC:** `localhost:8000` boş Next.js anasayfası gösterir; `/api/health` `{"ok": true}` döner.

### Faz 1 — Core Engine + CLI (2-3 oturum)
- [ ] `backend/core/extraction.py` — docx ve pdf reader'lar + unit testleri
- [ ] `backend/core/normalize.py` — Türkçe normalize + 5+ test case
- [ ] `backend/core/shingling.py` — k-gram üretici
- [ ] `backend/core/minhash.py` — datasketch wrapper
- [ ] `backend/core/matcher.py` — eşleşen pasaj lokalizasyonu
- [ ] `backend/core/cli.py` — `python -m backend.core.cli /path/to/folder` → JSON çıktı

**AC:** CLI bir klasördeki .docx/.pdf'leri okuyup şüpheli çiftleri JSON olarak basar. UI yok, DB yok.

### Faz 2 — Database + Settings (1 oturum)
- [ ] `backend/db/models.py` — yukarıdaki şema
- [ ] `backend/db/session.py` — async engine
- [ ] `backend/db/migrations/` — alembic init + ilk migration
- [ ] `backend/config.py` — `~/.kopya-tespit/` yolu, default settings yazma
- [ ] İlk çalıştırmada SQLite'ı oluştur, default ayarları seed et

**AC:** İlk çalıştırmada `~/.kopya-tespit/app.db` oluşur, settings tablosunda default değerler vardır.

### Faz 3 — Backend API (2-3 oturum)
- [ ] Tüm REST endpoint'leri (yukarıdaki tabloyu takip et)
- [ ] Upload handler: dosyayı `~/.kopya-tespit/uploads/{aid}/` altına kopyalar, extraction'ı arka planda yapar
- [ ] FastAPI BackgroundTask ile analiz tetikleme
- [ ] Status polling endpoint
- [ ] pytest + httpx ile her endpoint için en az 1 test

**AC:** API tek tek curl ile test edilebilir. Ders/ödev/submission CRUD çalışıyor. Faz 1 algoritması bağlanmış.

### Faz 4 — AI Layer (2 oturum)
- [ ] `backend/ai/llm_client.py` — OpenRouter chat-completions client (httpx)
- [ ] `backend/ai/embeddings.py` — yerel sentence-transformers
- [ ] `backend/ai/semantic_match.py` — cosine similarity
- [ ] `backend/ai/llm_judge.py` — JSON çıktılı çağrı
- [ ] `backend/ai/prompts.py`
- [ ] Settings test endpoint'leri (`/api/settings/test-*`)
- [ ] Mock LLM ile testler (gerçek API çağrısı yapmadan)

**AC:** Settings'e geçerli bir OpenRouter key girildiğinde, `/api/settings/test-llm` 200 + örnek yanıt döner. Embedding üretimi çalışıyor.

### Faz 5 — Pipeline Orchestrator (1 oturum)
- [ ] `backend/pipeline/orchestrator.py` — `run_analysis(assignment_id)` fonksiyonu
- [ ] 3 katmanı sırayla çalıştırır
- [ ] Progress kaydı: `assignments.progress` 0 → 1
- [ ] Hata durumunda `status="failed"`, error mesajı log

**AC:** Hazır submission'lı bir assignment için `/api/assignments/{id}/analyze` çağrısı sonucu DB'de `similarity_pairs` doluyor.

### Faz 6 — Frontend UI (3-4 oturum)
- [ ] Layout + navigation
- [ ] Dashboard
- [ ] Ders detay
- [ ] Ödev detay (upload UI dahil)
- [ ] Compare view (en zor sayfa, ekstra zaman ayır)
- [ ] Settings sayfası

**AC:** End-to-end: hoca yeni ders oluşturur → ödev ekler → 3-4 dosya yükler → analizi başlatır → sonuçları görür → bir çifti incelemek için Compare'e gider → flag'ler.

### Faz 7 — Eval (1-2 oturum)
- [ ] `backend/eval/synthetic.py` — sentetik dataset üretici
- [ ] `backend/eval/metrics.py` — precision/recall/F1
- [ ] `backend/eval/benchmark.py` — ablation runner
- [ ] `backend/eval/README.md` — nasıl çalıştırılır

**AC:** `uv run python -m backend.eval.benchmark` sonuç tablosunu yazdırır. Rapora alınabilir markdown formatında.

### Faz 8 — Polish (opsiyonel, demo öncesi)
- [ ] README.md tam yazıldı (screenshot'lar dahil)
- [ ] Ekran kayıtlı demo videosu (rapora link)
- [ ] PyInstaller ile tek dosyalı binary denemesi (Faz 2 hedefi)

---

## 13. Setup ve Çalıştırma

### İlk kurulum (geliştirici)
```bash
# 1. uv yükle (yoksa)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. proje
git clone <repo>
cd kopya-tespit

# 3. Python deps
uv sync

# 4. Frontend deps + build
cd frontend && npm install && npm run build && cd ..

# 5. Çalıştır
uv run python -m backend.main
```

### Geliştirme (frontend hot reload için)
- Backend: `uv run python -m backend.main --dev` (port 8000)
- Frontend: `cd frontend && npm run dev` (port 3000, backend'e proxy)
- Build alındığında frontend tek port'a çekilir.

### Test
```bash
uv run pytest                                  # tüm testler
uv run pytest tests/core/                      # sadece core
uv run python -m backend.eval.benchmark        # eval
```

---

## 14. Açık Kararlar / Ajan Sorabilir

Aşağıdaki noktalar plan içinde varsayım olarak kararlaştırıldı; ajan implementasyon sırasında alternatif önerebilir ama default olarak bunları kullanır:

1. **Proje adı:** Plan boyunca `kopya-tespit` placeholder kullanıldı. Faruk son adı belirleyecek.
2. **Default LLM modeli:** OpenRouter slug'ı `anthropic/claude-3.5-haiku` (ucuz, hızlı, Türkçe iyi). Hoca settings'ten model alanını değiştirerek diğer OpenRouter modellerine geçebilir.
3. **Auth:** Yok (local single-user). İleride paylaşılan lab makinesi için eklenebilir.
4. **Sürüm kontrolü:** Submission güncellemeleri yok — yüklenen dosya silinene kadar değişmez.
5. **Çoklu dil desteği:** UI sadece Türkçe. Multi-language ileri sürüm.

---

## 15. Ajan İçin Davranış Kuralları

1. **Plan dışına çıkma:** Yeni kütüphane eklemek istersen, gerekçesini PR mesajında belirt. Plan, default kararları içerir.
2. **Test yazmadan ilerleme:** Her core/ai modülü için en az 1 unit test. Test olmadan PR yok.
3. **Türkçe stringler:** UI metinleri, hata mesajları, log'lar Türkçe. Kod, docstring, commit mesajı İngilizce.
4. **Commit boyutu:** Bir commit = bir mantıksal değişiklik. Faz'ı tek commit'e sıkıştırma.
5. **SQLAlchemy 2.x sözdizimi:** `Mapped[...]` ve `mapped_column(...)` kullan; legacy `Column(...)` kullanma.
6. **Async-first:** Tüm IO async. Senkron sadece CPU-bound (MinHash hesabı vb.).
7. **Error handling:** Her endpoint için yapılandırılmış error response (`{"error": "...", "code": "..."}`).
8. **Logging:** `loguru` veya stdlib `logging` — yapılandırılmış. Print yok.
9. **Faz'ları sırayla bitir:** Faz X tamamlanmadan Faz X+1'e başlama (acceptance criteria sağlanmadan).

---

**Plan sonu.** Ajan bu dokümanı tek doğru kaynak olarak alır. Faruk değişiklik isterse plan güncellenir, sonra ajana iletilir.
