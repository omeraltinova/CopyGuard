# Project Materials

Bu klasör public repoda paylaşılabilecek örnek, benchmark ve sunum varlıklarının tek merkezidir.

| Yol | İçerik |
|---|---|
| `sample-assignments/` | Manuel test, demo ve seed scriptleri için örnek ödev dosyaları |
| `sample-assignments/hybrid-benchmark-5/` | Beş dosyalı `.txt` hibrit benchmark veri seti ve raporu |
| `benchmarks/hybrid-no-llm/` | Beş dosyalı `.docx` hibrit no-LLM benchmark veri seti, sonuç raporu ve ham JSON çıktı |
| `presentations/copyguard-ai/` | CopyGuard AI sunumu, PDF çıktısı, konuşma metni ve notlar |

## Kullanım Notları

- Örnek `.docx` dosyaları arayüzden manuel yükleme yapmak için doğrudan kullanılabilir.
- `scripts/seed_demo_ders.py`, `scripts/upload_ornek_odevler.py` ve `backend.eval` dosyaları örnek ödevleri `materials/sample-assignments/` altında arar.
- `frontend/scripts/export-presentation-pdf.mjs` sunum HTML ve PDF dosyalarını `materials/presentations/copyguard-ai/` altında kullanır.
- Gerçek öğrenci ödevleri, API anahtarları, yerel veritabanı ve model cache dosyaları bu klasöre eklenmemelidir.
