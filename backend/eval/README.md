# Eval / Benchmark

MinHash katmanini public ornek `.docx` veri seti uzerinde degerlendirir.

```powershell
uv run python -m backend.eval.benchmark
uv run python -m backend.eval.benchmark --json
uv run python -m backend.eval.benchmark --threshold 0.15
```

Default ground truth `backend/eval/synthetic.py` icindedir. Ornek dosyalar
`materials/sample-assignments/` altindadir.

Daha kapsamli hibrit no-LLM benchmark verisi, dosyalari ve ham ciktisi
`materials/benchmarks/hybrid-no-llm/` altinda tutulur. MinHash tek basina
paraphrase ve dusuk oranli kismi kopyayi bilerek kacirabilir; bu dosya ileride
embedding ve LLM katmanlari icin ablation sonuclarini genisletmek uzere tutulur.
