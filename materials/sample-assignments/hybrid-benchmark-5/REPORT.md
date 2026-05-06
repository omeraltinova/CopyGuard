# Hybrid Benchmark Report

## Scope

- Dataset folder: `materials/sample-assignments/hybrid-benchmark-5/`
- File format: UTF-8 `.txt` (supported by the app upload pipeline)
- Run mode: `hybrid`
- LLM usage: disabled with `skip_llm=true`
- Embedding model: local `intfloat/multilingual-e5-large`
- Isolation: benchmark was run against a temporary app directory so the normal project database was not touched

## Benchmark Files

1. `enerji_depolama_original.txt` - baseline document
2. `enerji_depolama_kopya.txt` - near-copy variant
3. `enerji_depolama_paraphrase.txt` - heavy paraphrase variant
4. `enerji_depolama_kismi.txt` - partial-copy variant
5. `sifir_guven_bagimsiz.txt` - negative control on a different topic

## Ground Truth

Primary scored pairs (`7` total):

- Suspicious: `original <-> kopya`
- Suspicious: `original <-> paraphrase`
- Suspicious: `original <-> kismi`
- Clean: `original <-> bagimsiz`
- Clean: `kopya <-> bagimsiz`
- Clean: `paraphrase <-> bagimsiz`
- Clean: `kismi <-> bagimsiz`

The remaining three pairs inside the `enerji_depolama_*` family were treated as secondary observations, not part of the primary scorecard.

## Success Rates

| Metric | Value |
|---|---:|
| Positive pair surfacing recall | `100.0%` (`3/3`) |
| Flagged accuracy | `57.1%` (`4/7`) |
| Flagged precision | `50.0%` (`3/6`) |
| Flagged recall | `100.0%` (`3/3`) |
| Flagged F1 | `66.7%` |
| Negative clean rate | `25.0%` (`1/4`) |

## Pair Results

| Pair | Expected | Surfaced | Flagged | Risk | Hybrid | Notes |
|---|---|---|---|---|---:|---|
| `enerji_depolama_original` / `enerji_depolama_kopya` | Suspicious | Yes | Yes | `high` | `0.817` | Strong match across all signals |
| `enerji_depolama_original` / `enerji_depolama_paraphrase` | Suspicious | Yes | Yes | `high` | `0.662` | MinHash missed it; semantic signals recovered it |
| `enerji_depolama_original` / `enerji_depolama_kismi` | Suspicious | Yes | Yes | `high` | `0.733` | Partial copy detected strongly |
| `enerji_depolama_original` / `sifir_guven_bagimsiz` | Clean | Yes | Yes | `medium` | `0.550` | False positive |
| `enerji_depolama_kopya` / `sifir_guven_bagimsiz` | Clean | Yes | Yes | `medium` | `0.551` | False positive |
| `enerji_depolama_paraphrase` / `sifir_guven_bagimsiz` | Clean | Yes | No | `medium` | `0.533` | Surfaced, but not flagged |
| `enerji_depolama_kismi` / `sifir_guven_bagimsiz` | Clean | Yes | Yes | `medium` | `0.549` | False positive |

## Secondary Observations

The three unscored intra-family pairs were also surfaced and flagged as suspicious:

- `enerji_depolama_kopya <-> enerji_depolama_kismi` -> `high`, `0.684`
- `enerji_depolama_kopya <-> enerji_depolama_paraphrase` -> `high`, `0.661`
- `enerji_depolama_kismi <-> enerji_depolama_paraphrase` -> `high`, `0.656`

This means the hybrid pipeline clustered the whole suspicious family together successfully.

## Findings

1. Hybrid mode without LLM achieved perfect recall on the three intended positive pairs.
2. The paraphrase case behaved as expected: `minhash_score` was absent, but embeddings, document semantic score, chunk overlap, and section semantic signals were strong enough to recover it.
3. Specificity was weak on the negative control. Three of four `* <-> sifir_guven_bagimsiz` pairs were flagged even though the topic was unrelated.
4. The main false-positive driver appears to be structural similarity. All five files were written as academic reports with the same canonical section layout, and the negative-control pairs still produced high `document_semantic_score` (`~0.86-0.87`) and high `max_section_semantic` (`~0.88-0.90`).
5. `risk_band` and `flagged` are not the same decision. One clean pair (`paraphrase <-> bagimsiz`) landed in `medium` risk with hybrid score `0.533`, but stayed unflagged because its trigger signals did not cross the hard flag thresholds.

## Bottom Line

For this five-file benchmark, the hybrid pipeline was strong at finding suspicious pairs without any LLM call, but it over-flagged structurally similar academic documents. In short:

- Detection strength on positives: good
- Separation from clean negatives: weak
- Most useful takeaway: embeddings and section semantics recover paraphrase well, but also create false positives when unrelated reports share the same academic structure
