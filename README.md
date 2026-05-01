# CopyGuard

CopyGuard, Türkçe öğrenci ödevleri için yerel çalışan kopya ve benzerlik analizi uygulamasıdır. Ders ve ödev bazında dosya yükler, analiz oturumlarını ayrı ayrı saklar, şüpheli çiftleri incelenebilir hale getirir ve HTML/CSV/SVG/PNG/tablo çıktıları üretir.

## Özellikler

- `.docx`, `.pdf`, `.pptx`, `.md` ve `.txt` dosyalarından metin çıkarma
- Türkçe metin temizleme, normalizasyon, shingle ve bölüm tespiti
- Hibrit analiz: MinHash, TF-IDF, embedding, bölüm skoru, blok örtüşmesi ve opsiyonel LLM yorumu
- Tam AI analizi: seçilen LLM sağlayıcısı ile çiftleri doğrudan değerlendirme
- Her analiz çalıştırmasını ayrı run olarak saklama ve eski sonuçlara geri dönebilme
- Hibrit ve Tam AI sonuçlarını yan yana karşılaştırma
- Canlı analiz durumu için SSE tabanlı UI güncellemesi
- Büyük raporlar için arama, filtreleme, sıralama ve sayfalı HTML tablo
- CSV, HTML rapor, görsel rapor ve tablo çıktıları

## Hızlı Başlangıç

```bash
make install
cp .env.example .env
make start-all
```

Uygulama varsayılan olarak şu adreste açılır:

```text
http://127.0.0.1:8000
```

Geliştirme modunda frontend ve backend ayrı çalışır:

```bash
make dev
```

## Ortam Ayarları

`.env.example` dosyasını `.env` olarak kopyalayıp gerekli değerleri düzenleyin.

Öne çıkan değişkenler:

| Değişken | Açıklama |
|---|---|
| `KOPYA_TESPIT_LLM_API_KEY` | Tam AI veya LLM yorumları için sağlayıcı API anahtarı |
| `KOPYA_TESPIT_OPENROUTER_API_KEY` | Eski OpenRouter değişkeni; yedek olarak desteklenir |
| `KOPYA_TESPIT_LLM_MODEL` | Kullanılacak LLM modeli |
| `KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL` | Yerel sentence-transformers modeli |
| `KOPYA_TESPIT_DATA_DIR` | Veritabanı, upload ve model cache klasörü |

Varsayılan veri klasörü:

```text
~/.kopya-tespit/
```

Bu klasörde SQLite veritabanı, yüklenen dosyalar, ayar dosyası ve yerel model cache tutulur.

## Kullanım Akışı

1. Sol menüden ders oluşturun veya mevcut dersi seçin.
2. Ders altında bir ödev oluşturun.
3. Ödeve `.docx`, `.pdf`, `.pptx`, `.md` veya `.txt` dosyaları yükleyin.
4. Ödev sayfasındaki sekmelerden ilgili bölümü açın: `Hazırlık`, `Dosyalar`, `İnceleme`, `Raporlar`.
5. `Hazırlık` sekmesinde analiz modunu seçin:
   - `Hibrit hızlı`: yerel sinyaller; AI çağrıları varsayılan olarak kapalıdır, istenirse açılır
   - `Tam AI`: çiftleri doğrudan LLM ile değerlendirme
   - `İkisini karşılaştır`: iki run üretip sonuç farklarını gösterme
6. Analizi başlatın ve ilerlemeyi UI üzerinden takip edin.
7. `İnceleme` sekmesinde şüpheli çiftleri açıp metinleri yan yana inceleyin.
8. Pairleri `İşaretli` veya `İncelendi` olarak işaretleyin.
9. `Raporlar` sekmesinden HTML, CSV, tablo, SVG veya PNG çıktı alın.

## Raporlar

Rapor merkezi seçili analiz run'ına göre çalışır. Farklı zamanlarda çalıştırılan analizler birbirinin üstüne yazılmaz; run seçimi değiştirildiğinde rapor ve görsel linkleri o oturuma göre üretilir.

Başlıca çıktılar:

| Çıktı | İçerik |
|---|---|
| HTML rapor | Pair arama, risk/durum filtresi, artan-azalan sıralama ve sayfalama |
| Çift skorları CSV | Tüm çift skorları |
| Yüksek risk CSV | Sadece yüksek riskli çiftler |
| Belge özeti CSV | Konu, anahtar kelime ve en yakın komşular |
| Görsel raporlar | Semantik ısı haritası, konu dağılımı, küme grafiği, dendrogram |
| Tablo görünümleri | Büyük veri setleri için SVG/PNG yerine sayfalı HTML tablo |

Büyük veri setlerinde görseller otomatik olarak sınırlı sayıda belgeyle çizilir. Tam veri için HTML tablo ve CSV raporları kullanılmalıdır.

## API Özeti

| Method | Path | Açıklama |
|---|---|---|
| `GET` | `/api/health` | Sağlık kontrolü |
| `GET` | `/api/courses` | Dersleri listele |
| `POST` | `/api/courses` | Ders oluştur |
| `GET` | `/api/courses/{id}` | Ders detayı ve ödev listesi |
| `PATCH` | `/api/courses/{id}` | Ders güncelle |
| `DELETE` | `/api/courses/{id}` | Ders sil |
| `POST` | `/api/courses/{id}/assignments` | Ödev oluştur |
| `GET` | `/api/assignments/{id}` | Ödev detayı ve dosyalar |
| `PATCH` | `/api/assignments/{id}` | Ödev güncelle |
| `DELETE` | `/api/assignments/{id}` | Ödev sil |
| `POST` | `/api/assignments/{id}/submissions` | Dosya yükle |
| `DELETE` | `/api/submissions/{id}` | Dosya sil |
| `POST` | `/api/assignments/{id}/analyze` | Analiz başlat |
| `POST` | `/api/assignments/{id}/pause` | Analizi duraklat |
| `POST` | `/api/assignments/{id}/resume` | Analize devam et |
| `POST` | `/api/assignments/{id}/stop` | Analizi yarıda bırak |
| `POST` | `/api/assignments/{id}/reset-analysis` | Analiz sonuçlarını sıfırla |
| `GET` | `/api/assignments/{id}/events` | Canlı analiz durumu |
| `GET` | `/api/assignments/{id}/runs` | Analiz run geçmişi |
| `GET` | `/api/assignments/{id}/runs/compare` | Hibrit ve Tam AI karşılaştırması |
| `GET` | `/api/assignments/{id}/pairs?run_id=...` | Seçili run çiftleri |
| `GET` | `/api/assignments/{id}/report.html?run_id=...` | HTML rapor |
| `GET` | `/api/assignments/{id}/report.csv?run_id=...` | CSV rapor |
| `GET` | `/api/assignments/{id}/visuals/{name}.svg?run_id=...` | Görsel SVG |
| `GET` | `/api/assignments/{id}/visuals/{name}.png?run_id=...` | Görsel PNG |
| `GET` | `/api/assignments/{id}/visuals/{name}.table.html?run_id=...` | Görselin tablo görünümü |
| `GET` | `/api/pairs/{id}` | Pair detayı ve tam metin |
| `PATCH` | `/api/pairs/{id}` | Pair durumunu güncelle |
| `GET` | `/api/settings` | Ayarları oku |
| `PUT` | `/api/settings` | Ayarları güncelle |
| `GET` | `/api/settings/models` | LLM API model listesini oku |

## Komutlar

| Komut | Açıklama |
|---|---|
| `make install` | Backend ve frontend bağımlılıklarını kurar |
| `make build` | Frontend üretim build'i alır |
| `make start` | Backend sunucusunu başlatır |
| `make start-all` | Frontend build + backend başlatma |
| `make dev` | Geliştirme sunucularını başlatır |
| `make help` | Kullanılabilir komutları listeler |

## Geliştirme ve Test

```bash
python -m pytest
ruff check backend tests
npm --prefix frontend run lint
npm --prefix frontend run build
```

Bu projede `.venv` kullanılıyorsa komutları `.venv/bin/python -m ...` şeklinde çalıştırabilirsiniz.

## Sınırlar

- Taranmış PDF/OCR kapsam dışıdır.
- Tam AI ve LLM yorumu için geçerli sağlayıcı API anahtarı gerekir.
- Yerel embedding modeli ilk kullanımda indirilebilir ve model boyutuna göre zaman alabilir.
- Çok büyük ödev setlerinde SVG/PNG görseller özetlenir; tam veri tablo ve CSV raporlarında tutulur.

## Dokümantasyon

Ek mimari notları ve ortam ayrıntıları için [docs/README.md](docs/README.md) dosyasına bakın.
