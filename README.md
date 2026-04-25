# Kopya Tespit

Türkçe öğrenci ödevleri için geliştirilmiş, **local-first** çalışan kopya/intihal tespit uygulaması.

Uygulama şu anda web arayüzünden:

- **Ders oluşturma**
- **Ödev oluşturma**
- **Çoklu `.docx` / `.pdf` yükleme**
- **MinHash tabanlı analiz başlatma**
- **Şüpheli çiftleri listeleme**
- **Yan yana karşılaştırma ve eşleşen pasajları vurgulama**
- **Flag / reviewed işaretleme**

akışını destekler.

## Mevcut Durum

`PLAN.md` ana yol haritasıdır. Şu anki uygulama durumu:

| Faz | Durum | Not |
| --- | ---: | --- |
| Faz 0 — Setup | Tamamlandı | FastAPI + Next.js static export + `uv` setup hazır. |
| Faz 1 — Core Engine + CLI | Tamamlandı | `.docx` / `.pdf` okuma, Türkçe normalize, shingling, MinHash, matcher ve CLI var. |
| Faz 2 — Database + Settings | Tamamlandı | SQLite, SQLAlchemy modelleri, `~/.kopya-tespit` veri yolu ve default settings seed edildi. |
| Faz 3 — Backend API | Tamamlandı | Ders, ödev, upload, analiz, status, pair ve settings endpointleri tam. |
| Faz 4 — AI Layer | Kısmi / beklemede | Settings test endpointleri stub; embedding + LLM judge henüz pipeline’a bağlı değil. |
| Faz 5 — Pipeline Orchestrator | Tamamlandı | DB bağlantılı MinHash analizi `similarity_pairs` tablosuna yazıyor. |
| Faz 6 — Frontend UI | Tamamlandı | Daraltılmış sol sidebar, kompakt navbar ile web UI çalışıyor. |
| Faz 7 — Eval | Beklemede | Benchmark/eval modülleri henüz eklenmedi. |
| Faz 8 — Polish | Beklemede | Demo polish, screenshot, paketleme henüz yapılmadı. |

## Mimari Notlar

- **Local-first:** Öğrenci dosyaları `~/.kopya-tespit/uploads/` altında yerel makinede tutulur.
- **Veritabanı:** SQLite dosyası `~/.kopya-tespit/app.db`.
- **Ayarlar:** Default ayarlar `~/.kopya-tespit/config.json` ve `settings` tablosuna yazılır.
- **Tek port:** Frontend build çıktısı `backend/static/` altından FastAPI tarafından servis edilir.
- **Mevcut tespit yöntemi:** Web UI şu anda hızlı ve deterministik **MinHash** katmanıyla çalışır.
- **AI katmanı:** Planlanan embedding + LLM hakem katmanı için altyapı dependency/config seviyesinde var, fakat karar pipeline’ına tam entegre değildir.

## Kurulum

Proje kökünde:

```powershell
uv sync
```

Frontend bağımlılıkları:

```powershell
npm --prefix frontend install
```

## Build

```powershell
npm --prefix frontend run build
```

Build çıktısı `backend/static/` altına kopyalanır.

## Çalıştırma

```powershell
uv run python -m backend.main
```

Tarayıcıdan aç:

```text
http://127.0.0.1:8000
```

## Web UI Kullanımı

1. Sol menüde **Dersler** başlığının yanındaki `+` butonuyla yeni ders oluştur.
2. Seçili ders altında **Ödevler** başlığının yanındaki `+` butonuyla yeni ödev oluştur.
3. Ana panelde `.docx` veya `.pdf` dosyalarını yükle.
4. En az iki dosya yüklendikten sonra **Analizi başlat** butonuna bas.
5. **Şüpheli çiftler** listesinde sonuçları gör.
6. `İncele` butonuyla compare panelinde iki metni yan yana aç.
7. Vurgulanan pasajları kontrol edip gerekirse `Flag` / `İncelendi` işaretlerini kullan.

## Sağlık Kontrolü

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/health
```

Beklenen yanıt:

```json
{"ok": true}
```

## Test

Tüm testler:

```powershell
uv run pytest
```

Core testleri:

```powershell
uv run pytest tests/core/
```

DB testleri:

```powershell
uv run pytest tests/db/
```

Lint:

```powershell
uv run ruff check backend tests
```

Frontend build doğrulama:

```powershell
npm --prefix frontend run build
```

## Son Doğrulama Notu

Son doğrulamada sistem şu şekilde test edildi (2026-04-25):

- `/api/health` 200 döndü.
- Yeni ders oluşturuldu.
- Yeni ödev oluşturuldu.
- İki benzer `.docx` dosyası yüklendi.
- Analiz `completed` durumuna geldi.
- `similarity_pairs` içinde 1 çift üretildi.
- MinHash skoru `1.0` döndü.
- Compare için matched span listesi döndü.
- Frontend build başarılı (`npm --prefix frontend run build`).
- Backend lint ve testler geçti (`uv run ruff check backend tests`, `uv run pytest` — 16 passed).
- UI kompakt sidebar + navbar düzeninde güncellendi.

Bu, mevcut **MinHash tabanlı ödev algılama MVP’sinin düzgün çalıştığını** gösteriyor.

## API Özeti

Başlıca endpointler:

- `GET /api/courses`
- `POST /api/courses`
- `GET /api/courses/{course_id}`
- `PATCH /api/courses/{course_id}`
- `DELETE /api/courses/{course_id}`
- `POST /api/courses/{course_id}/assignments`
- `GET /api/assignments/{assignment_id}`
- `DELETE /api/assignments/{assignment_id}`
- `POST /api/assignments/{assignment_id}/submissions`
- `POST /api/assignments/{assignment_id}/analyze`
- `GET /api/assignments/{assignment_id}/status`
- `GET /api/assignments/{assignment_id}/pairs`
- `GET /api/pairs/{pair_id}`
- `PATCH /api/pairs/{pair_id}`
- `GET /api/settings`
- `PUT /api/settings`

## Bilinen Sınırlar

- Mevcut web analizi **direkt/çok yakın kopyaları** iyi yakalar.
- Paraphrase tespiti için embedding katmanının pipeline’a bağlanması gerekir.
- LLM hakem endpointleri şu an gerçek sağlayıcı çağrısı yapmıyor.
- Taranmış PDF/OCR desteği yok.
- Eval/benchmark modülleri henüz tamamlanmadı.

## Sonraki Mantıklı Adımlar

1. Embedding tabanlı semantik eşleşmeyi `run_analysis` içine eklemek.
2. LLM judge ile kategori/güven/açıklama üretmek.
3. Settings UI’ını gerçek model/API key düzenlemeye açmak.
4. Eval/benchmark raporunu üretmek.
5. Compare view’da passage navigasyonu ve daha iyi renk kodlaması yapmak.
