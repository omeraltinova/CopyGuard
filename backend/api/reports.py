from __future__ import annotations

import csv
import json
from html import escape
from io import BytesIO, StringIO
from typing import Any

VISUAL_SUBMISSION_LIMIT = 80


def pairs_csv(pairs: list[dict[str, Any]]) -> str:
    output = StringIO()
    fieldnames = [
        "risk_band",
        "hybrid_score",
        "submission_a_name",
        "submission_b_name",
        "minhash_score",
        "document_semantic_score",
        "embedding_score",
        "tfidf_score",
        "chunk_overlap_score",
        "max_section_ngram",
        "max_section_semantic",
        "max_section_label",
        "llm_category",
        "llm_confidence",
        "flagged",
        "reviewed",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for pair in pairs:
        writer.writerow({key: pair.get(key) for key in fieldnames})
    return output.getvalue()


def high_risk_pairs_csv(pairs: list[dict[str, Any]]) -> str:
    return pairs_csv([pair for pair in pairs if pair.get("risk_band") == "high"])


def per_document_summary_csv(submissions: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> str:
    output = StringIO()
    fieldnames = ["student_name", "filename", "topic_cluster", "topic_keywords", "top_neighbors"]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for submission in submissions:
        name = submission.get("student_name")
        neighbors = _top_neighbors(str(name), pairs)
        writer.writerow(
            {
                "student_name": name,
                "filename": submission.get("filename"),
                "topic_cluster": submission.get("topic_cluster"),
                "topic_keywords": ", ".join(submission.get("topic_keywords") or []),
                "top_neighbors": "; ".join(neighbors),
            }
        )
    return output.getvalue()


def pairs_html_report(assignment: dict[str, Any], pairs: list[dict[str, Any]]) -> str:
    title = escape(str(assignment.get("title") or "Ödev Raporu"))
    report_data = _report_rows_json(pairs)
    script = _report_interactions_script()
    return f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title} - CopyGuard report</title>
  <style>
    body {{ font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 32px; color: #1d1b16; background: #f4efe4; }}
    h1 {{ margin: 0 0 8px; }}
    .meta {{ color: rgba(29,27,22,.65); margin-bottom: 24px; }}
    .toolbar {{ display: flex; flex-wrap: wrap; align-items: end; gap: 12px; margin: 0 0 16px; padding: 12px; border: 1px solid rgba(29,27,22,.12); background: rgba(255,255,255,.28); border-radius: 10px; }}
    .control {{ display: grid; gap: 4px; min-width: 160px; }}
    .control span {{ color: rgba(29,27,22,.58); font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }}
    input, select {{ min-height: 36px; border: 1px solid rgba(29,27,22,.18); border-radius: 8px; background: rgba(255,255,255,.55); color: #1d1b16; padding: 7px 10px; font: inherit; }}
    input:focus, select:focus, button:focus-visible {{ outline: 2px solid rgba(86,98,70,.38); outline-offset: 2px; }}
    .count {{ margin-left: auto; color: rgba(29,27,22,.58); font-size: 12px; }}
    .pager {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 10px; margin-top: 12px; color: rgba(29,27,22,.64); font-size: 12px; }}
    .pager button {{ min-height: 34px; border: 1px solid rgba(29,27,22,.16); border-radius: 8px; background: rgba(255,255,255,.42); color: #1d1b16; cursor: pointer; padding: 6px 11px; }}
    .pager button:disabled {{ cursor: default; opacity: .38; }}
    .pager .page-size {{ display: inline-flex; align-items: center; gap: 6px; }}
    table {{ width: 100%; border-collapse: collapse; background: rgba(255,255,255,.35); }}
    th, td {{ border-bottom: 1px solid rgba(29,27,22,.12); padding: 10px; text-align: left; vertical-align: top; }}
    th {{ font-size: 12px; text-transform: uppercase; letter-spacing: .08em; color: #566246; }}
    .sort-btn {{ display: inline-flex; align-items: center; gap: 6px; border: 0; background: transparent; color: inherit; cursor: pointer; font: inherit; font-weight: 800; letter-spacing: inherit; padding: 0; text-transform: inherit; }}
    .sort-indicator {{ min-width: 1em; color: rgba(86,98,70,.55); }}
    .risk-high {{ color: #b8542f; font-weight: 700; }}
    .risk-medium {{ color: #8a641c; font-weight: 700; }}
    .risk-low {{ color: #566246; font-weight: 700; }}
    .muted {{ color: rgba(29,27,22,.58); font-size: 12px; }}
  </style>
</head>
<body>
  <h1>{title}</h1>
  <div class="meta">Toplam çift: {len(pairs)} · Rapor yerel olarak üretildi.</div>
  <div class="toolbar" aria-label="Rapor filtreleri">
    <label class="control">
      <span>Çift ara</span>
      <input id="pair-search" type="search" placeholder="Öğrenci veya dosya adı" autocomplete="off" />
    </label>
    <label class="control">
      <span>Risk</span>
      <select id="risk-filter">
        <option value="">Tüm riskler</option>
        <option value="high">Yüksek</option>
        <option value="medium">Orta</option>
        <option value="low">Düşük</option>
      </select>
    </label>
    <label class="control">
      <span>Durum</span>
      <select id="status-filter">
        <option value="">Tüm durumlar</option>
        <option value="flagged">Flagli</option>
        <option value="reviewed">İncelendi</option>
        <option value="unreviewed">İncelenmedi</option>
      </select>
    </label>
    <span id="visible-count" class="count"></span>
  </div>
  <table id="pairs-table">
    <thead>
      <tr>
        <th><button type="button" class="sort-btn" data-sort="risk">Risk <span class="sort-indicator" data-sort-indicator="risk">↕</span></button></th>
        <th><button type="button" class="sort-btn" data-sort="pair">Çift <span class="sort-indicator" data-sort-indicator="pair">↕</span></button></th>
        <th><button type="button" class="sort-btn" data-sort="score">Skorlar <span class="sort-indicator" data-sort-indicator="score">↕</span></button></th>
        <th><button type="button" class="sort-btn" data-sort="ai">AI Yorumu <span class="sort-indicator" data-sort-indicator="ai">↕</span></button></th>
        <th><button type="button" class="sort-btn" data-sort="status">Durum <span class="sort-indicator" data-sort-indicator="status">↕</span></button></th>
      </tr>
    </thead>
    <tbody id="pairs-body"><tr class="empty-row"><td colspan="5">Rapor yükleniyor.</td></tr></tbody>
  </table>
  <div class="pager" aria-label="Rapor sayfalama">
    <button id="prev-page" type="button">Önceki</button>
    <span id="page-info"></span>
    <button id="next-page" type="button">Sonraki</button>
    <label class="page-size">
      Satır
      <select id="page-size">
        <option value="100">100</option>
        <option value="250" selected>250</option>
        <option value="500">500</option>
        <option value="1000">1000</option>
      </select>
    </label>
  </div>
  <script type="application/json" id="report-data">{report_data}</script>
  {script}
</body>
</html>"""


def visual_table_report(
    assignment: dict[str, Any],
    submissions: list[dict[str, Any]],
    pairs: list[dict[str, Any]],
    visual_kind: str,
) -> str:
    title_map = {
        "semantic-heatmap": "Semantic heatmap tablosu",
        "topic-distribution": "Konu dağılımı tablosu",
        "cluster-plot": "Cluster plot tablosu",
        "dendrogram": "Dendrogram tablosu",
    }
    title = title_map.get(visual_kind, "Rapor tablosu")
    assignment_title = escape(str(assignment.get("title") or "Ödev Raporu"))
    columns, rows = _visual_table_rows(submissions, pairs, visual_kind)
    header = "".join(
        f'<th><button type="button" class="sort-btn" data-table-sort="{index}">{escape(column)} '
        f'<span class="sort-indicator" data-table-sort-indicator="{index}">↕</span></button></th>'
        for index, column in enumerate(columns)
    )
    data = _json_for_html(rows)
    script = _visual_table_script()
    return f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(title)} - {assignment_title}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 32px; color: #1d1b16; background: #f4efe4; }}
    h1 {{ margin: 0 0 6px; }}
    .meta {{ color: rgba(29,27,22,.62); margin-bottom: 22px; }}
    .toolbar {{ display: flex; flex-wrap: wrap; align-items: end; gap: 12px; margin: 0 0 16px; padding: 12px; border: 1px solid rgba(29,27,22,.12); background: rgba(255,255,255,.28); border-radius: 10px; }}
    .control {{ display: grid; gap: 4px; min-width: min(320px, 100%); }}
    .control span {{ color: rgba(29,27,22,.58); font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }}
    input, select {{ min-height: 36px; border: 1px solid rgba(29,27,22,.18); border-radius: 8px; background: rgba(255,255,255,.55); color: #1d1b16; padding: 7px 10px; font: inherit; }}
    input:focus, select:focus, button:focus-visible {{ outline: 2px solid rgba(86,98,70,.38); outline-offset: 2px; }}
    .count {{ margin-left: auto; color: rgba(29,27,22,.58); font-size: 12px; }}
    .table-wrap {{ overflow-x: auto; border: 1px solid rgba(29,27,22,.12); border-radius: 10px; background: rgba(255,255,255,.28); }}
    table {{ width: 100%; min-width: 760px; border-collapse: collapse; }}
    th, td {{ border-bottom: 1px solid rgba(29,27,22,.12); padding: 10px; text-align: left; vertical-align: top; }}
    tr:last-child td {{ border-bottom: 0; }}
    th {{ white-space: nowrap; font-size: 12px; text-transform: uppercase; letter-spacing: .08em; color: #566246; }}
    .sort-btn {{ display: inline-flex; align-items: center; gap: 6px; border: 0; background: transparent; color: inherit; cursor: pointer; font: inherit; font-weight: 800; letter-spacing: inherit; padding: 0; text-transform: inherit; }}
    .sort-indicator {{ min-width: 1em; color: rgba(86,98,70,.55); }}
    .pager {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 10px; margin-top: 12px; color: rgba(29,27,22,.64); font-size: 12px; }}
    .pager button {{ min-height: 34px; border: 1px solid rgba(29,27,22,.16); border-radius: 8px; background: rgba(255,255,255,.42); color: #1d1b16; cursor: pointer; padding: 6px 11px; }}
    .pager button:disabled {{ cursor: default; opacity: .38; }}
    .pager .page-size {{ display: inline-flex; align-items: center; gap: 6px; }}
  </style>
</head>
<body>
  <h1>{escape(title)}</h1>
  <div class="meta">{assignment_title} · Toplam satır: {len(rows)}</div>
  <div class="toolbar" aria-label="Tablo filtreleri">
    <label class="control">
      <span>Tabloda ara</span>
      <input id="visual-table-search" type="search" placeholder="Öğrenci, dosya, konu veya skor" autocomplete="off" />
    </label>
    <span id="visual-table-count" class="count"></span>
  </div>
  <div class="table-wrap">
    <table>
      <thead><tr>{header}</tr></thead>
      <tbody id="visual-table-body"><tr><td colspan="{len(columns)}">Tablo yükleniyor.</td></tr></tbody>
    </table>
  </div>
  <div class="pager" aria-label="Tablo sayfalama">
    <button id="visual-prev-page" type="button">Önceki</button>
    <span id="visual-page-info"></span>
    <button id="visual-next-page" type="button">Sonraki</button>
    <label class="page-size">
      Satır
      <select id="visual-page-size">
        <option value="100">100</option>
        <option value="250" selected>250</option>
        <option value="500">500</option>
        <option value="1000">1000</option>
      </select>
    </label>
  </div>
  <script type="application/json" id="visual-table-data">{data}</script>
  {script}
</body>
</html>"""


def pair_html_report(pair: dict[str, Any], text_a: str, text_b: str) -> str:
    title = f"{pair.get('submission_a_name') or 'A'} ↔ {pair.get('submission_b_name') or 'B'}"
    return f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(title)} - Pair Report</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 28px; color: #1d1b16; background: #f4efe4; }}
    h1 {{ text-align: center; }}
    .grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }}
    pre {{ white-space: pre-wrap; background: rgba(255,255,255,.45); border: 1px solid rgba(29,27,22,.12); padding: 16px; border-radius: 10px; max-height: 75vh; overflow: auto; }}
    .meta {{ text-align: center; margin-bottom: 18px; color: rgba(29,27,22,.65); }}
    mark {{ background: rgba(200,155,60,.35); padding: 0 2px; border-radius: 3px; }}
  </style>
</head>
<body>
  <h1>{escape(title)}</h1>
  <div class="meta">Risk: {escape(str(pair.get('risk_band')))} {_pct(pair.get('hybrid_score'))}</div>
  <div class="grid">
    <pre>{_highlight_text(text_a, pair.get('matched_spans') or [], 'a')}</pre>
    <pre>{_highlight_text(text_b, pair.get('matched_spans') or [], 'b')}</pre>
  </div>
</body>
</html>"""


def _report_row_payload(pair: dict[str, Any]) -> dict[str, Any]:
    band = str(pair.get("risk_band") or "low")
    raw_score = _numeric_value(pair.get("hybrid_score"))
    score = _pct(pair.get("hybrid_score"))
    raw_names = f"{pair.get('submission_a_name') or 'A'} ↔ {pair.get('submission_b_name') or 'B'}"
    scores = " · ".join(
        item
        for item in (
            f"MH {_pct(pair.get('minhash_score'))}",
            f"Doc {_pct(pair.get('document_semantic_score'))}",
            f"Emb {_pct(pair.get('embedding_score'))}",
            f"TF-IDF {_pct(pair.get('tfidf_score'))}",
            f"Blok {_pct(pair.get('chunk_overlap_score'))}",
            f"Bölüm {_pct(pair.get('max_section_ngram'))}",
        )
        if item
    )
    raw_ai = str(pair.get("llm_category") or "-")
    status = []
    if pair.get("flagged"):
        status.append("Flagli")
    if pair.get("reviewed"):
        status.append("İncelendi")
    status_text = ", ".join(status) or "-"
    return {
        "risk": band,
        "riskLabel": _risk_label(band),
        "score": raw_score,
        "scoreLabel": score,
        "pair": raw_names,
        "scores": scores,
        "ai": raw_ai,
        "flagged": bool(pair.get("flagged")),
        "reviewed": bool(pair.get("reviewed")),
        "status": status_text,
    }


def _report_rows_json(pairs: list[dict[str, Any]]) -> str:
    return _json_for_html([_report_row_payload(pair) for pair in pairs])


def _json_for_html(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return raw.translate(str.maketrans({"<": "\\u003c", ">": "\\u003e", "&": "\\u0026"}))


def _numeric_value(value: Any) -> float:
    return float(value) if isinstance(value, int | float) else 0.0


def _report_interactions_script() -> str:
    return """<script type="module">
const tbody = document.getElementById('pairs-body');
const dataElement = document.getElementById('report-data');
const searchInput = document.getElementById('pair-search');
const riskFilter = document.getElementById('risk-filter');
const statusFilter = document.getElementById('status-filter');
const visibleCount = document.getElementById('visible-count');
const pageInfo = document.getElementById('page-info');
const prevPage = document.getElementById('prev-page');
const nextPage = document.getElementById('next-page');
const pageSizeSelect = document.getElementById('page-size');
const riskRank = { low: 1, medium: 2, high: 3 };
const collator = new Intl.Collator('tr-TR', { numeric: true, sensitivity: 'base' });
const records = JSON.parse(dataElement?.textContent || '[]').map((record, index) => ({
  index,
  risk: String(record.risk || ''),
  riskLabel: String(record.riskLabel || record.risk || ''),
  riskRank: riskRank[record.risk] ?? 0,
  score: Number(record.score || 0),
  scoreLabel: String(record.scoreLabel || '-'),
  pair: String(record.pair || ''),
  pairSearch: String(record.pair || '').toLocaleLowerCase('tr-TR'),
  scores: String(record.scores || ''),
  ai: String(record.ai || '-'),
  status: String(record.status || '-'),
  flagged: Boolean(record.flagged),
  reviewed: Boolean(record.reviewed),
}));
const sortCache = new Map();
let orderedRecords = records;
let filteredRecords = [];
let sortState = { key: '', dir: 'desc' };
let currentPage = 1;
let pageSize = Number(pageSizeSelect?.value || 250);
let filterFrame = 0;

function rowValue(record, key) {
  if (key === 'risk') return record.riskRank;
  if (key === 'score') return record.score;
  if (key === 'pair') return record.pair;
  if (key === 'ai') return record.ai;
  if (key === 'status') return record.status;
  return '';
}

function compareRows(left, right) {
  const a = rowValue(left, sortState.key);
  const b = rowValue(right, sortState.key);
  if (typeof a === 'number' && typeof b === 'number') {
    const result = a - b || left.index - right.index;
    return sortState.dir === 'asc' ? result : -result;
  }
  const result = collator.compare(String(a), String(b)) || left.index - right.index;
  return sortState.dir === 'asc' ? result : -result;
}

function matchesStatus(record, status) {
  if (!status) return true;
  if (status === 'flagged') return record.flagged;
  if (status === 'reviewed') return record.reviewed;
  if (status === 'unreviewed') return !record.reviewed;
  return true;
}

function sortRows() {
  const cacheKey = `${sortState.key}:${sortState.dir}`;
  if (!sortCache.has(cacheKey)) {
    sortCache.set(cacheKey, records.slice().sort(compareRows));
  }
  orderedRecords = sortCache.get(cacheKey);
}

function createCell(text, className = '') {
  const cell = document.createElement('td');
  if (className) cell.className = className;
  cell.textContent = text;
  return cell;
}

function createRow(record) {
  const row = document.createElement('tr');
  row.appendChild(createCell(`${record.riskLabel} ${record.scoreLabel}`, `risk-${record.risk}`));
  row.appendChild(createCell(record.pair));
  row.appendChild(createCell(record.scores, 'muted'));
  row.appendChild(createCell(record.ai));
  row.appendChild(createCell(record.status));
  return row;
}

function renderPage() {
  const total = filteredRecords.length;
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  currentPage = Math.min(Math.max(1, currentPage), pageCount);
  const start = (currentPage - 1) * pageSize;
  const end = Math.min(start + pageSize, total);
  const fragment = document.createDocumentFragment();

  if (!total) {
    const row = document.createElement('tr');
    const cell = createCell('Raporlanacak çift yok.');
    cell.colSpan = 5;
    row.appendChild(cell);
    fragment.appendChild(row);
  } else {
    for (let index = start; index < end; index += 1) {
      fragment.appendChild(createRow(filteredRecords[index]));
    }
  }

  tbody?.replaceChildren(fragment);
  if (visibleCount) {
    visibleCount.textContent = total
      ? `Gösterilen: ${start + 1}-${end}/${total} · Toplam ${records.length}`
      : `Gösterilen: 0/${records.length}`;
  }
  if (pageInfo) pageInfo.textContent = `${currentPage}/${pageCount}`;
  if (prevPage) prevPage.disabled = currentPage <= 1;
  if (nextPage) nextPage.disabled = currentPage >= pageCount;
}

function updateSortIndicators() {
  document.querySelectorAll('[data-sort-indicator]').forEach(indicator => {
    indicator.textContent = indicator.dataset.sortIndicator === sortState.key
      ? (sortState.dir === 'asc' ? '↑' : '↓')
      : '↕';
  });
}

function applyReportControls(resetPage = true) {
  if (resetPage) currentPage = 1;
  const query = (searchInput?.value || '').trim().toLocaleLowerCase('tr-TR');
  const risk = riskFilter?.value || '';
  const status = statusFilter?.value || '';
  filteredRecords = orderedRecords.filter(record => (
    (!query || record.pairSearch.includes(query))
      && (!risk || record.risk === risk)
      && matchesStatus(record, status)
  ));
  renderPage();
  updateSortIndicators();
}

function scheduleFilter() {
  if (filterFrame) cancelAnimationFrame(filterFrame);
  filterFrame = requestAnimationFrame(() => {
    filterFrame = 0;
    applyReportControls();
  });
}

document.querySelectorAll('[data-sort]').forEach(button => {
  button.addEventListener('click', () => {
    const key = button.dataset.sort || 'score';
    const defaultDir = key === 'pair' || key === 'ai' || key === 'status' ? 'asc' : 'desc';
    sortState = sortState.key === key
      ? { key, dir: sortState.dir === 'asc' ? 'desc' : 'asc' }
      : { key, dir: defaultDir };
    sortRows();
    applyReportControls();
  });
});

[searchInput, riskFilter, statusFilter].forEach(control => {
  control?.addEventListener('input', scheduleFilter);
  control?.addEventListener('change', scheduleFilter);
});

prevPage?.addEventListener('click', () => {
  currentPage -= 1;
  renderPage();
});
nextPage?.addEventListener('click', () => {
  currentPage += 1;
  renderPage();
});
pageSizeSelect?.addEventListener('change', () => {
  pageSize = Number(pageSizeSelect.value || 250);
  currentPage = 1;
  renderPage();
});

applyReportControls();
</script>"""


def _visual_table_rows(
    submissions: list[dict[str, Any]],
    pairs: list[dict[str, Any]],
    visual_kind: str,
) -> tuple[list[str], list[dict[str, Any]]]:
    if visual_kind == "semantic-heatmap":
        columns = ["Risk", "Çift", "Hibrit", "Doküman", "Embedding", "MinHash", "TF-IDF", "Durum"]
        rows = []
        for pair in pairs:
            band = str(pair.get("risk_band") or "low")
            pair_label = (
                f"{pair.get('submission_a_name') or 'A'} ↔ {pair.get('submission_b_name') or 'B'}"
            )
            status = _pair_status(pair)
            rows.append(
                {
                    "cells": [
                        _risk_label(band),
                        pair_label,
                        _pct(pair.get("hybrid_score")),
                        _pct(pair.get("document_semantic_score")),
                        _pct(pair.get("embedding_score")),
                        _pct(pair.get("minhash_score")),
                        _pct(pair.get("tfidf_score")),
                        status,
                    ],
                    "sort": [
                        {"low": 1, "medium": 2, "high": 3}.get(band, 0),
                        pair_label,
                        _numeric_value(pair.get("hybrid_score")),
                        _numeric_value(pair.get("document_semantic_score")),
                        _numeric_value(pair.get("embedding_score")),
                        _numeric_value(pair.get("minhash_score")),
                        _numeric_value(pair.get("tfidf_score")),
                        status,
                    ],
                }
            )
        return columns, rows

    if visual_kind == "topic-distribution":
        columns = ["Konu", "Belge", "Anahtar kelimeler"]
        cluster_rows = _topic_distribution_rows(submissions)
        return columns, cluster_rows

    columns = ["Konu", "Öğrenci", "Dosya", "Anahtar kelimeler", "En yakın komşular"]
    rows = []
    for submission in submissions:
        cluster = submission.get("topic_cluster")
        cluster_label = f"Konu {cluster + 1}" if isinstance(cluster, int) else "-"
        student = str(submission.get("student_name") or "-")
        filename = str(submission.get("filename") or "-")
        keywords = ", ".join(submission.get("topic_keywords") or [])
        neighbors = "; ".join(_top_neighbors(student, pairs, limit=3))
        rows.append(
            {
                "cells": [cluster_label, student, filename, keywords or "-", neighbors or "-"],
                "sort": [
                    cluster if isinstance(cluster, int) else 999999,
                    student,
                    filename,
                    keywords,
                    neighbors,
                ],
            }
        )
    return columns, rows


def _topic_distribution_rows(submissions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts: dict[int, int] = {}
    keywords: dict[int, list[str]] = {}
    for submission in submissions:
        cluster = submission.get("topic_cluster")
        if not isinstance(cluster, int):
            continue
        counts[cluster] = counts.get(cluster, 0) + 1
        if cluster not in keywords:
            raw_keywords = submission.get("topic_keywords")
            keywords[cluster] = raw_keywords if isinstance(raw_keywords, list) else []
    return [
        {
            "cells": [
                f"Konu {cluster + 1}",
                str(counts[cluster]),
                ", ".join(keywords.get(cluster, [])[:8]) or "-",
            ],
            "sort": [cluster, counts[cluster], ", ".join(keywords.get(cluster, [])[:8])],
        }
        for cluster in sorted(counts)
    ]


def _visual_table_script() -> str:
    return """<script type="module">
const tbody = document.getElementById('visual-table-body');
const dataElement = document.getElementById('visual-table-data');
const searchInput = document.getElementById('visual-table-search');
const visibleCount = document.getElementById('visual-table-count');
const pageInfo = document.getElementById('visual-page-info');
const prevPage = document.getElementById('visual-prev-page');
const nextPage = document.getElementById('visual-next-page');
const pageSizeSelect = document.getElementById('visual-page-size');
const collator = new Intl.Collator('tr-TR', { numeric: true, sensitivity: 'base' });
const records = JSON.parse(dataElement?.textContent || '[]').map((row, index) => {
  const cells = Array.isArray(row.cells) ? row.cells.map(value => String(value ?? '-')) : [];
  const sort = Array.isArray(row.sort) ? row.sort : cells;
  return {
    index,
    cells,
    sort,
    search: cells.join(' ').toLocaleLowerCase('tr-TR'),
  };
});
let sortState = { index: -1, dir: 'asc' };
let sortedRecords = records;
let filteredRecords = records.slice();
let currentPage = 1;
let pageSize = Number(pageSizeSelect?.value || 250);
let filterFrame = 0;

function sortValue(record) {
  return record.sort[sortState.index] ?? record.cells[sortState.index] ?? '';
}

function compareRecords(left, right) {
  const a = sortValue(left);
  const b = sortValue(right);
  if (typeof a === 'number' && typeof b === 'number') {
    const result = a - b || left.index - right.index;
    return sortState.dir === 'asc' ? result : -result;
  }
  const result = collator.compare(String(a), String(b)) || left.index - right.index;
  return sortState.dir === 'asc' ? result : -result;
}

function createCell(value) {
  const cell = document.createElement('td');
  cell.textContent = value;
  return cell;
}

function renderPage() {
  const total = filteredRecords.length;
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  currentPage = Math.min(Math.max(1, currentPage), pageCount);
  const start = (currentPage - 1) * pageSize;
  const end = Math.min(start + pageSize, total);
  const fragment = document.createDocumentFragment();

  if (!total) {
    const row = document.createElement('tr');
    const cell = createCell('Gösterilecek satır yok.');
    cell.colSpan = document.querySelectorAll('[data-table-sort]').length || 1;
    row.appendChild(cell);
    fragment.appendChild(row);
  } else {
    for (let index = start; index < end; index += 1) {
      const row = document.createElement('tr');
      filteredRecords[index].cells.forEach(value => row.appendChild(createCell(value)));
      fragment.appendChild(row);
    }
  }

  tbody?.replaceChildren(fragment);
  if (visibleCount) {
    visibleCount.textContent = total
      ? `Gösterilen: ${start + 1}-${end}/${total} · Toplam ${records.length}`
      : `Gösterilen: 0/${records.length}`;
  }
  if (pageInfo) pageInfo.textContent = `${currentPage}/${pageCount}`;
  if (prevPage) prevPage.disabled = currentPage <= 1;
  if (nextPage) nextPage.disabled = currentPage >= pageCount;
}

function updateSortIndicators() {
  document.querySelectorAll('[data-table-sort-indicator]').forEach(indicator => {
    indicator.textContent = Number(indicator.dataset.tableSortIndicator) === sortState.index
      ? (sortState.dir === 'asc' ? '↑' : '↓')
      : '↕';
  });
}

function applyFilter(resetPage = true) {
  if (resetPage) currentPage = 1;
  const query = (searchInput?.value || '').trim().toLocaleLowerCase('tr-TR');
  filteredRecords = query
    ? sortedRecords.filter(record => record.search.includes(query))
    : sortedRecords;
  renderPage();
  updateSortIndicators();
}

function scheduleFilter() {
  if (filterFrame) cancelAnimationFrame(filterFrame);
  filterFrame = requestAnimationFrame(() => {
    filterFrame = 0;
    applyFilter();
  });
}

document.querySelectorAll('[data-table-sort]').forEach(button => {
  button.addEventListener('click', () => {
    const index = Number(button.dataset.tableSort || 0);
    sortState = sortState.index === index
      ? { index, dir: sortState.dir === 'asc' ? 'desc' : 'asc' }
      : { index, dir: 'asc' };
    sortedRecords = records.slice().sort(compareRecords);
    applyFilter();
  });
});

searchInput?.addEventListener('input', scheduleFilter);
prevPage?.addEventListener('click', () => {
  currentPage -= 1;
  renderPage();
});
nextPage?.addEventListener('click', () => {
  currentPage += 1;
  renderPage();
});
pageSizeSelect?.addEventListener('change', () => {
  pageSize = Number(pageSizeSelect.value || 250);
  currentPage = 1;
  renderPage();
});

applyFilter();
</script>"""


def _top_neighbors(student_name: str, pairs: list[dict[str, Any]], limit: int = 5) -> list[str]:
    neighbors = []
    for pair in pairs:
        left = str(pair.get("submission_a_name") or "")
        right = str(pair.get("submission_b_name") or "")
        if student_name not in {left, right}:
            continue
        other = right if left == student_name else left
        neighbors.append((float(pair.get("hybrid_score") or 0.0), other))
    neighbors.sort(reverse=True)
    return [f"{name} ({_pct(score)})" for score, name in neighbors[:limit]]


def _pair_status(pair: dict[str, Any]) -> str:
    status = []
    if pair.get("flagged"):
        status.append("Flagli")
    if pair.get("reviewed"):
        status.append("İncelendi")
    return ", ".join(status) or "-"


def _highlight_text(text: str, spans: list[dict[str, Any]], side: str) -> str:
    key_start = f"{side}_start"
    key_end = f"{side}_end"
    ranges = sorted(
        (
            (int(span[key_start]), int(span[key_end]))
            for span in spans
            if key_start in span and key_end in span and int(span[key_end]) > int(span[key_start])
        ),
        key=lambda item: item[0],
    )
    parts = []
    cursor = 0
    for start, end in ranges[:80]:
        start = max(0, min(len(text), start))
        end = max(start, min(len(text), end))
        if start < cursor:
            continue
        parts.append(escape(text[cursor:start]))
        parts.append(f"<mark>{escape(text[start:end])}</mark>")
        cursor = end
    parts.append(escape(text[cursor:]))
    return "".join(parts)


def _pct(value: Any) -> str:
    if not isinstance(value, int | float):
        return "-"
    return f"%{round(value * 100)}"


def _risk_label(band: str) -> str:
    return {"low": "Düşük", "medium": "Orta", "high": "Yüksek"}.get(band, band)


def semantic_heatmap_svg(submissions: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> str:
    total_submissions = len(submissions)
    submissions, pairs = _limit_visual_dataset(submissions, pairs)
    size = max(1, len(submissions))
    names = [
        str(sub.get("student_name") or sub.get("filename") or index + 1)
        for index, sub in enumerate(submissions)
    ]
    max_name_len = max((len(name) for name in names), default=8)
    cell = max(46, min(70, max_name_len * 4))
    label_w = max(150, max_name_len * 8 + 28)
    top = max(96, max_name_len * 7 + 44)
    width = label_w + size * cell + 48
    height = top + size * cell + 44
    id_to_index = {str(sub["id"]): index for index, sub in enumerate(submissions)}
    matrix = [[0.0 for _ in range(size)] for _ in range(size)]
    for i in range(size):
        matrix[i][i] = 1.0
    for pair in pairs:
        left = id_to_index.get(str(pair.get("submission_a_id")))
        right = id_to_index.get(str(pair.get("submission_b_id")))
        if left is None or right is None:
            continue
        value = (
            pair.get("document_semantic_score")
            or pair.get("embedding_score")
            or pair.get("hybrid_score")
            or 0.0
        )
        matrix[left][right] = matrix[right][left] = float(value)

    cells = []
    labels = []
    for i, name in enumerate(names):
        y = top + i * cell + cell / 2 + 4
        labels.append(
            f'<text x="{label_w - 10}" y="{y:.1f}" text-anchor="end" font-size="11" fill="#1d1b16">{escape(name)}</text>'
        )
        top_x = label_w + i * cell + cell / 2
        labels.append(
            f'<text x="{top_x:.1f}" y="{top - 16}" text-anchor="start" font-size="10" fill="#1d1b16" transform="rotate(-55 {top_x:.1f} {top - 16})">{escape(name)}</text>'
        )
        for j in range(size):
            value = max(0.0, min(1.0, matrix[i][j]))
            fill = _heat_color(value)
            x = label_w + j * cell
            y0 = top + i * cell
            cells.append(
                f'<rect x="{x}" y="{y0}" width="{cell - 2}" height="{cell - 2}" fill="{fill}" rx="4" />'
            )
            cells.append(
                f'<text x="{x + cell / 2:.1f}" y="{y0 + cell / 2 + 4:.1f}" text-anchor="middle" font-size="9" fill="#1d1b16">{round(value * 100)}</text>'
            )

    note = _visual_limit_svg_note(width, height, total_submissions, len(submissions))
    return _svg(width, height, "Semantic Heatmap", "".join(labels + cells) + note)


def topic_distribution_svg(submissions: list[dict[str, Any]]) -> str:
    counts: dict[int, int] = {}
    keywords: dict[int, list[str]] = {}
    for sub in submissions:
        cluster = sub.get("topic_cluster")
        if not isinstance(cluster, int):
            continue
        counts[cluster] = counts.get(cluster, 0) + 1
        if cluster not in keywords:
            kw = sub.get("topic_keywords")
            keywords[cluster] = kw if isinstance(kw, list) else []
    if not counts:
        return _svg(520, 150, "Konu Dağılımı", _center_text(520, 82, "Konu kümesi henüz yok."))

    bar_w = 340
    row_h = 34
    width = 620
    height = 70 + len(counts) * row_h
    max_count = max(counts.values())
    parts = []
    for row, cluster in enumerate(sorted(counts)):
        y = 52 + row * row_h
        count = counts[cluster]
        w = int(bar_w * (count / max_count))
        label = f"Konu {cluster + 1}"
        kw = _short_label(", ".join(keywords.get(cluster, [])[:4]), 58)
        parts.append(
            f'<text x="24" y="{y + 17}" font-size="12" fill="#1d1b16">{escape(label)}</text>'
        )
        parts.append(
            f'<rect x="110" y="{y}" width="{w}" height="22" rx="5" fill="#566246" opacity="0.82" />'
        )
        parts.append(
            f'<text x="{min(118 + w, width - 82)}" y="{y + 16}" font-size="11" fill="#1d1b16">{count} belge</text>'
        )
        if kw:
            parts.append(
                f'<text x="110" y="{y + 33}" font-size="10" fill="rgba(29,27,22,.62)">{escape(kw)}</text>'
            )
    return _svg(width, height, "Konu Dağılımı", "".join(parts))


def cluster_plot_svg(submissions: list[dict[str, Any]]) -> str:
    total_submissions = len(submissions)
    submissions = _limit_visual_submissions(submissions)
    grouped = _group_submissions_by_cluster(submissions)
    if not grouped:
        return _svg(520, 150, "Cluster Plot", _center_text(520, 82, "Konu kümesi henüz yok."))

    cluster_count = len(grouped)
    col_w = 180
    width = max(720, 80 + cluster_count * col_w)
    height = 120 + max(len(items) for items in grouped.values()) * 54
    parts = []
    for col, (cluster, items) in enumerate(sorted(grouped.items())):
        x = 54 + col * col_w
        parts.append(
            f'<text x="{x + 18}" y="58" text-anchor="middle" font-size="13" font-weight="700" fill="#566246">Konu {cluster + 1}</text>'
        )
        for row, sub in enumerate(items):
            y = 92 + row * 54
            label = _short_label(str(sub.get("student_name") or sub.get("filename") or row + 1), 20)
            parts.append(f'<circle cx="{x + 18}" cy="{y}" r="16" fill="#b8542f" opacity="0.82" />')
            parts.append(
                f'<text x="{x + 18}" y="{y + 4}" text-anchor="middle" font-size="10" font-weight="700" fill="#f4efe4">{escape(label[:1].upper())}</text>'
            )
            parts.append(
                f'<text x="{x + 42}" y="{y + 4}" font-size="11" fill="#1d1b16">{escape(label)}</text>'
            )
    parts.append(_visual_limit_svg_note(width, height, total_submissions, len(submissions)))
    return _svg(width, height, "Cluster Plot", "".join(parts))


def dendrogram_svg(submissions: list[dict[str, Any]]) -> str:
    total_submissions = len(submissions)
    submissions = _limit_visual_submissions(submissions)
    grouped = _group_submissions_by_cluster(submissions)
    if not grouped:
        return _svg(520, 150, "Dendrogram", _center_text(520, 82, "Konu kümesi henüz yok."))

    row_h = 30
    rows = sum(len(items) for items in grouped.values())
    width = 720
    height = 80 + rows * row_h + len(grouped) * 18
    parts = []
    root_x = 40
    cluster_x = 190
    doc_x = 360
    y_cursor = 60
    cluster_midpoints = []
    for cluster, items in sorted(grouped.items()):
        start_y = y_cursor
        for sub in items:
            y = y_cursor
            label = _short_label(str(sub.get("student_name") or sub.get("filename") or y), 42)
            parts.append(
                f'<line x1="{cluster_x}" y1="{y}" x2="{doc_x}" y2="{y}" stroke="#c89b3c" stroke-width="2" />'
            )
            parts.append(f'<circle cx="{doc_x}" cy="{y}" r="4" fill="#b8542f" />')
            parts.append(
                f'<text x="{doc_x + 14}" y="{y + 4}" font-size="11" fill="#1d1b16">{escape(label)}</text>'
            )
            y_cursor += row_h
        end_y = y_cursor - row_h
        mid_y = (start_y + end_y) / 2
        cluster_midpoints.append(mid_y)
        parts.append(
            f'<line x1="{cluster_x}" y1="{start_y}" x2="{cluster_x}" y2="{end_y}" stroke="#566246" stroke-width="2" />'
        )
        parts.append(
            f'<line x1="{root_x}" y1="{mid_y}" x2="{cluster_x}" y2="{mid_y}" stroke="#566246" stroke-width="2" />'
        )
        parts.append(
            f'<text x="{cluster_x + 8}" y="{mid_y - 7}" font-size="11" font-weight="700" fill="#566246">Konu {cluster + 1}</text>'
        )
        y_cursor += 18

    if cluster_midpoints:
        parts.append(
            f'<line x1="{root_x}" y1="{min(cluster_midpoints)}" x2="{root_x}" y2="{max(cluster_midpoints)}" stroke="#1d1b16" stroke-width="2" />'
        )
        parts.append(
            f'<circle cx="{root_x}" cy="{sum(cluster_midpoints) / len(cluster_midpoints):.1f}" r="5" fill="#1d1b16" />'
        )
    parts.append(_visual_limit_svg_note(width, height, total_submissions, len(submissions)))
    return _svg(width, height, "Dendrogram", "".join(parts))


def semantic_heatmap_png(submissions: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> bytes:
    total_submissions = len(submissions)
    submissions, pairs = _limit_visual_dataset(submissions, pairs)
    matrix, labels = _similarity_matrix(submissions, pairs)
    fig, ax = _plt().subplots(figsize=(max(7, len(labels) * 0.65), max(5, len(labels) * 0.55)))
    im = ax.imshow(matrix, cmap="YlOrBr", vmin=0, vmax=1)
    ax.set_xticks(range(len(labels)), labels=labels, rotation=45, ha="right")
    ax.set_yticks(range(len(labels)), labels=labels)
    ax.set_title(_visual_title("Semantic Heatmap", total_submissions, len(submissions)))
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    return _figure_png(fig)


def topic_distribution_png(submissions: list[dict[str, Any]]) -> bytes:
    grouped = _group_submissions_by_cluster(submissions)
    labels = [f"Konu {cluster + 1}" for cluster in sorted(grouped)]
    counts = [len(grouped[cluster]) for cluster in sorted(grouped)]
    fig, ax = _plt().subplots(figsize=(7, max(3, len(labels) * 0.45)))
    ax.barh(labels, counts, color="#566246")
    ax.set_title("Konu Dağılımı")
    ax.set_xlabel("Belge")
    return _figure_png(fig)


def cluster_plot_png(submissions: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> bytes:
    total_submissions = len(submissions)
    submissions, pairs = _limit_visual_dataset(submissions, pairs)
    matrix, labels = _similarity_matrix(submissions, pairs)
    if len(labels) >= 2:
        from sklearn.decomposition import PCA

        coords = PCA(n_components=2).fit_transform(matrix)
    else:
        coords = [[0.0, 0.0]]
    clusters = [
        sub.get("topic_cluster") if isinstance(sub.get("topic_cluster"), int) else 0
        for sub in submissions
    ]
    fig, ax = _plt().subplots(figsize=(7, 5))
    scatter = ax.scatter(
        [p[0] for p in coords], [p[1] for p in coords], c=clusters, cmap="tab10", s=80
    )
    for (x, y), label in zip(coords, labels, strict=False):
        ax.annotate(label, (x, y), xytext=(5, 5), textcoords="offset points", fontsize=8)
    ax.set_title(_visual_title("Cluster Plot", total_submissions, len(submissions)))
    if len(set(clusters)) > 1:
        fig.colorbar(scatter, ax=ax, fraction=0.046, pad=0.04)
    return _figure_png(fig)


def dendrogram_png(submissions: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> bytes:
    total_submissions = len(submissions)
    submissions, pairs = _limit_visual_dataset(submissions, pairs)
    matrix, labels = _similarity_matrix(submissions, pairs)
    fig, ax = _plt().subplots(figsize=(max(7, len(labels) * 0.6), 5))
    if len(labels) >= 2:
        from scipy.cluster.hierarchy import dendrogram, linkage
        from scipy.spatial.distance import squareform

        distance = 1.0 - matrix
        distance[distance < 0] = 0
        condensed = squareform(distance, checks=False)
        dendrogram(linkage(condensed, method="average"), labels=labels, ax=ax, leaf_rotation=45)
    else:
        ax.text(0.5, 0.5, "Dendrogram için en az 2 belge gerekir.", ha="center", va="center")
    ax.set_title(_visual_title("Dendrogram", total_submissions, len(submissions)))
    return _figure_png(fig)


def _limit_visual_dataset(
    submissions: list[dict[str, Any]],
    pairs: list[dict[str, Any]],
    limit: int = VISUAL_SUBMISSION_LIMIT,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if len(submissions) <= limit:
        return submissions, pairs
    limited_submissions = _limit_visual_submissions(submissions, pairs, limit)
    selected_ids = {str(submission.get("id")) for submission in limited_submissions}
    limited_pairs = [
        pair
        for pair in pairs
        if str(pair.get("submission_a_id")) in selected_ids
        and str(pair.get("submission_b_id")) in selected_ids
    ]
    return limited_submissions, limited_pairs


def _limit_visual_submissions(
    submissions: list[dict[str, Any]],
    pairs: list[dict[str, Any]] | None = None,
    limit: int = VISUAL_SUBMISSION_LIMIT,
) -> list[dict[str, Any]]:
    if len(submissions) <= limit:
        return submissions
    rank: dict[str, tuple[float, int]] = {
        str(submission.get("id")): (0.0, 0) for submission in submissions
    }
    for pair in pairs or []:
        score = max(
            _numeric_value(pair.get("hybrid_score")),
            _numeric_value(pair.get("document_semantic_score")),
            _numeric_value(pair.get("embedding_score")),
            _numeric_value(pair.get("minhash_score")),
        )
        for key in (str(pair.get("submission_a_id")), str(pair.get("submission_b_id"))):
            current_score, count = rank.get(key, (0.0, 0))
            rank[key] = (max(current_score, score), count + 1)

    def sort_key(submission: dict[str, Any]) -> tuple[float, int, str]:
        score, count = rank.get(str(submission.get("id")), (0.0, 0))
        name = str(submission.get("student_name") or submission.get("filename") or "")
        return (-score, -count, name)

    return sorted(submissions, key=sort_key)[:limit]


def _visual_title(title: str, total: int, shown: int) -> str:
    note = _visual_limit_note(total, shown)
    return f"{title} ({note})" if note else title


def _visual_limit_note(total: int, shown: int) -> str:
    if total <= shown:
        return ""
    return f"{shown}/{total} belge gösteriliyor; tüm veri tablo ve CSV raporlarında."


def _visual_limit_svg_note(width: int, height: int, total: int, shown: int) -> str:
    note = _visual_limit_note(total, shown)
    if not note:
        return ""
    return (
        f'<text x="{width / 2:.1f}" y="{height - 14}" text-anchor="middle" '
        f'font-size="11" fill="rgba(29,27,22,.62)">{escape(note)}</text>'
    )


def _similarity_matrix(submissions: list[dict[str, Any]], pairs: list[dict[str, Any]]):
    import numpy as np

    labels = [
        str(sub.get("student_name") or sub.get("filename") or index + 1)
        for index, sub in enumerate(submissions)
    ]
    ids = {str(sub.get("id")): index for index, sub in enumerate(submissions)}
    matrix = np.eye(len(submissions), dtype=float)
    for pair in pairs:
        left = ids.get(str(pair.get("submission_a_id")))
        right = ids.get(str(pair.get("submission_b_id")))
        if left is None or right is None:
            continue
        score = (
            pair.get("document_semantic_score")
            or pair.get("embedding_score")
            or pair.get("hybrid_score")
            or 0.0
        )
        matrix[left, right] = matrix[right, left] = float(score)
    return matrix, labels


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def _figure_png(fig) -> bytes:
    buffer = BytesIO()
    fig.tight_layout()
    fig.savefig(buffer, format="png", dpi=150)
    _plt().close(fig)
    return buffer.getvalue()


def _group_submissions_by_cluster(
    submissions: list[dict[str, Any]],
) -> dict[int, list[dict[str, Any]]]:
    grouped: dict[int, list[dict[str, Any]]] = {}
    for sub in submissions:
        cluster = sub.get("topic_cluster")
        if isinstance(cluster, int):
            grouped.setdefault(cluster, []).append(sub)
    return grouped


def _svg(width: int, height: int, title: str, body: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="100%" height="100%" fill="#f4efe4" />
  <text x="{width / 2:.1f}" y="30" text-anchor="middle" font-size="18" font-weight="700" fill="#1d1b16">{escape(title)}</text>
  {body}
</svg>"""


def _center_text(width: int, y: int, value: str) -> str:
    return f'<text x="{width / 2:.1f}" y="{y}" text-anchor="middle" font-size="13" fill="#1d1b16">{escape(value)}</text>'


def _heat_color(value: float) -> str:
    red = int(244 - (244 - 184) * value)
    green = int(239 - (239 - 84) * value)
    blue = int(228 - (228 - 47) * value)
    return f"rgb({red},{green},{blue})"


def _short_label(value: str, limit: int = 16) -> str:
    return value if len(value) <= limit else f"{value[: limit - 1]}…"
