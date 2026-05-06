# CopyGuard Hybrid No-LLM Benchmark

Date: 2026-05-05

This benchmark uses five formatted Turkish `.docx` assignment files to test CopyGuard's existing hybrid analysis pipeline without any LLM call.

## Test Files

Files are stored in `materials/benchmarks/hybrid-no-llm/files/`.

| File | Student | Scenario |
|---|---:|---|
| `01_ozgun_intihal_tespit_raporu.docx` | Benchmark Öğrenci 01 | Original report about local hybrid plagiarism detection |
| `02_yakin_kopya_intihal_tespit_raporu.docx` | Benchmark Öğrenci 02 | Near/exact copy of file 01 with reordered paragraphs |
| `03_paraphrase_intihal_tespit_raporu.docx` | Benchmark Öğrenci 03 | Semantic paraphrase of file 01 |
| `04_kismi_kopya_enerji_panosu.docx` | Benchmark Öğrenci 04 | Mostly unrelated energy-dashboard report with copied findings/limitations from file 01 |
| `05_bagimsiz_kutuphane_sureci.docx` | Benchmark Öğrenci 05 | Independent unrelated library-process report |

All files include a title, metadata table, numbered Turkish section headings, paragraph structure, and a references section.

## Run Configuration

| Item | Value |
|---|---|
| Pipeline | Existing `backend.pipeline.orchestrator.run_analysis()` |
| Mode | `hybrid` |
| LLM calls | Disabled with `skip_llm=True` |
| LLM result check | All saved pairs have `llm_category = null` |
| Database/app dir | Isolated temp dir: `/private/tmp/copyguard-benchmark-1778004015` |
| Embedding model | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| Runtime | 94.378 seconds |
| Raw output | `materials/benchmarks/hybrid-no-llm/raw_results.json` |

The default project embedding model is `intfloat/multilingual-e5-large`, but this run used the smaller multilingual MiniLM model through `KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL` to keep the benchmark practical in the local environment while still exercising the embedding path.

## Success Definition

There are 10 possible file pairs from 5 files.

A prediction is counted as suspicious when CopyGuard saves the pair and either:

- `flagged = true`
- or `risk_band` is `medium` or `high`

Expected suspicious pairs:

| Pair | Expected reason |
|---|---|
| Öğrenci 01 - Öğrenci 02 | Near/exact copy |
| Öğrenci 01 - Öğrenci 03 | Full-document paraphrase |
| Öğrenci 01 - Öğrenci 04 | Partial copied findings/limitations |
| Öğrenci 02 - Öğrenci 03 | Copy/paraphrase relationship through same source |
| Öğrenci 02 - Öğrenci 04 | Partial copied findings/limitations |
| Öğrenci 03 - Öğrenci 04 | Weaker paraphrase/partial-source relationship |

Expected clean pairs:

| Pair | Expected reason |
|---|---|
| Öğrenci 01 - Öğrenci 05 | Unrelated |
| Öğrenci 02 - Öğrenci 05 | Unrelated |
| Öğrenci 03 - Öğrenci 05 | Unrelated |
| Öğrenci 04 - Öğrenci 05 | Unrelated |

## Success Rates

| Metric | Result |
|---|---:|
| Total assertions | 10 |
| True positives | 5 |
| True negatives | 4 |
| False positives | 0 |
| False negatives | 1 |
| Accuracy | 9/10 = 90.00% |
| Recall on suspicious pairs | 5/6 = 83.33% |
| Precision on suspicious predictions | 5/5 = 100.00% |
| Specificity on clean pairs | 4/4 = 100.00% |

## Pair-Level Results

| Pair | Expected | Predicted | Outcome | Risk | Hybrid | MinHash | Doc semantic | TF-IDF | Section n-gram | Flagged |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| Öğrenci 01 - Öğrenci 02 | Suspicious | Suspicious | TP | high | 0.952 | 0.938 | 0.866 | 0.994 | 1.000 | true |
| Öğrenci 01 - Öğrenci 03 | Suspicious | Suspicious | TP | medium | 0.432 | - | 0.895 | 0.149 | - | false |
| Öğrenci 01 - Öğrenci 04 | Suspicious | Suspicious | TP | low | 0.330 | 0.195 | 0.176 | 0.291 | 0.569 | true |
| Öğrenci 01 - Öğrenci 05 | Clean | Clean | TN | - | - | - | - | - | - | - |
| Öğrenci 02 - Öğrenci 03 | Suspicious | Suspicious | TP | medium | 0.404 | - | 0.801 | 0.149 | - | false |
| Öğrenci 02 - Öğrenci 04 | Suspicious | Suspicious | TP | low | 0.358 | 0.203 | 0.265 | 0.291 | 0.569 | true |
| Öğrenci 02 - Öğrenci 05 | Clean | Clean | TN | - | - | - | - | - | - | - |
| Öğrenci 03 - Öğrenci 04 | Suspicious | Clean | FN | - | - | - | - | - | - | - |
| Öğrenci 03 - Öğrenci 05 | Clean | Clean | TN | - | - | - | - | - | - | - |
| Öğrenci 04 - Öğrenci 05 | Clean | Clean | TN | - | - | - | - | - | - | - |

## Findings

The hybrid pipeline detected the strong direct-copy case cleanly. The near-copy pair reached `risk_band=high`, with very high MinHash, TF-IDF, document semantic, and section n-gram scores.

The paraphrase case was detected when compared against the original and near-copy files. These detections were driven mainly by document-level semantic similarity, not MinHash. This is expected for rewritten text.

The partial-copy file was detected against the original and near-copy files even though the final `risk_band` stayed `low`. It was still marked suspicious because `flagged=true`, mainly from section n-gram overlap. This means review workflows should not rely only on `risk_band`; `flagged` is important for partial-copy cases.

There were no false positives against the unrelated library-process report. This is a useful sign that the benchmark's independent file is sufficiently different and the current thresholds are conservative.

The only miss was `Öğrenci 03 - Öğrenci 04`. This is the weakest expected positive because file 03 is a paraphrase of the original, while file 04 copies only selected original sections and is otherwise about a different topic. With LLM disabled, the local candidate-generation step did not create this pair, so no downstream score was saved.

## Practical Interpretation

For this five-file benchmark, the hybrid no-LLM setup is strong on direct copy, near copy, and original-to-paraphrase detection. It is also conservative on unrelated work. The main weakness is second-order partial/paraphrase overlap where neither exact n-gram overlap nor direct semantic candidate generation is strong enough to include the pair.
