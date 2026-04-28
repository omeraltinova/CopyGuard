from __future__ import annotations

import csv
from html import escape
from io import BytesIO, StringIO
from typing import Any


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
    rows = "\n".join(_pair_row(pair) for pair in pairs)
    title = escape(str(assignment.get("title") or "Ödev Raporu"))
    return f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title} - Kopya Tespit Raporu</title>
  <style>
    body {{ font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 32px; color: #1d1b16; background: #f4efe4; }}
    h1 {{ margin: 0 0 8px; }}
    .meta {{ color: rgba(29,27,22,.65); margin-bottom: 24px; }}
    table {{ width: 100%; border-collapse: collapse; background: rgba(255,255,255,.35); }}
    th, td {{ border-bottom: 1px solid rgba(29,27,22,.12); padding: 10px; text-align: left; vertical-align: top; }}
    th {{ font-size: 12px; text-transform: uppercase; letter-spacing: .08em; color: #566246; }}
    .risk-high {{ color: #b8542f; font-weight: 700; }}
    .risk-medium {{ color: #8a641c; font-weight: 700; }}
    .risk-low {{ color: #566246; font-weight: 700; }}
    .muted {{ color: rgba(29,27,22,.58); font-size: 12px; }}
  </style>
</head>
<body>
  <h1>{title}</h1>
  <div class="meta">Toplam çift: {len(pairs)} · Rapor yerel olarak üretildi.</div>
  <table>
    <thead>
      <tr><th>Risk</th><th>Çift</th><th>Skorlar</th><th>AI Yorumu</th><th>Durum</th></tr>
    </thead>
    <tbody>{rows or '<tr><td colspan="5">Raporlanacak çift yok.</td></tr>'}</tbody>
  </table>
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


def _pair_row(pair: dict[str, Any]) -> str:
    band = str(pair.get("risk_band") or "low")
    score = _pct(pair.get("hybrid_score"))
    names = f"{escape(str(pair.get('submission_a_name') or 'A'))} ↔ {escape(str(pair.get('submission_b_name') or 'B'))}"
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
    ai = escape(str(pair.get("llm_category") or "-"))
    status = []
    if pair.get("flagged"):
        status.append("Flagli")
    if pair.get("reviewed"):
        status.append("İncelendi")
    return f"""
      <tr>
        <td class="risk-{escape(band)}">{escape(_risk_label(band))} {score}</td>
        <td>{names}</td>
        <td class="muted">{escape(scores)}</td>
        <td>{ai}</td>
        <td>{escape(', '.join(status) or '-')}</td>
      </tr>"""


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
        value = pair.get("document_semantic_score") or pair.get("embedding_score") or pair.get("hybrid_score") or 0.0
        matrix[left][right] = matrix[right][left] = float(value)

    cells = []
    labels = []
    for i, name in enumerate(names):
        y = top + i * cell + cell / 2 + 4
        labels.append(f'<text x="{label_w - 10}" y="{y:.1f}" text-anchor="end" font-size="11" fill="#1d1b16">{escape(name)}</text>')
        top_x = label_w + i * cell + cell / 2
        labels.append(f'<text x="{top_x:.1f}" y="{top - 16}" text-anchor="start" font-size="10" fill="#1d1b16" transform="rotate(-55 {top_x:.1f} {top - 16})">{escape(name)}</text>')
        for j in range(size):
            value = max(0.0, min(1.0, matrix[i][j]))
            fill = _heat_color(value)
            x = label_w + j * cell
            y0 = top + i * cell
            cells.append(f'<rect x="{x}" y="{y0}" width="{cell - 2}" height="{cell - 2}" fill="{fill}" rx="4" />')
            cells.append(f'<text x="{x + cell / 2:.1f}" y="{y0 + cell / 2 + 4:.1f}" text-anchor="middle" font-size="9" fill="#1d1b16">{round(value * 100)}</text>')

    return _svg(width, height, "Semantic Heatmap", "".join(labels + cells))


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
        parts.append(f'<text x="24" y="{y + 17}" font-size="12" fill="#1d1b16">{escape(label)}</text>')
        parts.append(f'<rect x="110" y="{y}" width="{w}" height="22" rx="5" fill="#566246" opacity="0.82" />')
        parts.append(f'<text x="{min(118 + w, width - 82)}" y="{y + 16}" font-size="11" fill="#1d1b16">{count} belge</text>')
        if kw:
            parts.append(f'<text x="110" y="{y + 33}" font-size="10" fill="rgba(29,27,22,.62)">{escape(kw)}</text>')
    return _svg(width, height, "Konu Dağılımı", "".join(parts))


def cluster_plot_svg(submissions: list[dict[str, Any]]) -> str:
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
        parts.append(f'<text x="{x + 18}" y="58" text-anchor="middle" font-size="13" font-weight="700" fill="#566246">Konu {cluster + 1}</text>')
        for row, sub in enumerate(items):
            y = 92 + row * 54
            label = _short_label(str(sub.get("student_name") or sub.get("filename") or row + 1), 20)
            parts.append(f'<circle cx="{x + 18}" cy="{y}" r="16" fill="#b8542f" opacity="0.82" />')
            parts.append(f'<text x="{x + 18}" y="{y + 4}" text-anchor="middle" font-size="10" font-weight="700" fill="#f4efe4">{escape(label[:1].upper())}</text>')
            parts.append(f'<text x="{x + 42}" y="{y + 4}" font-size="11" fill="#1d1b16">{escape(label)}</text>')
    return _svg(width, height, "Cluster Plot", "".join(parts))


def dendrogram_svg(submissions: list[dict[str, Any]]) -> str:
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
            parts.append(f'<line x1="{cluster_x}" y1="{y}" x2="{doc_x}" y2="{y}" stroke="#c89b3c" stroke-width="2" />')
            parts.append(f'<circle cx="{doc_x}" cy="{y}" r="4" fill="#b8542f" />')
            parts.append(f'<text x="{doc_x + 14}" y="{y + 4}" font-size="11" fill="#1d1b16">{escape(label)}</text>')
            y_cursor += row_h
        end_y = y_cursor - row_h
        mid_y = (start_y + end_y) / 2
        cluster_midpoints.append(mid_y)
        parts.append(f'<line x1="{cluster_x}" y1="{start_y}" x2="{cluster_x}" y2="{end_y}" stroke="#566246" stroke-width="2" />')
        parts.append(f'<line x1="{root_x}" y1="{mid_y}" x2="{cluster_x}" y2="{mid_y}" stroke="#566246" stroke-width="2" />')
        parts.append(f'<text x="{cluster_x + 8}" y="{mid_y - 7}" font-size="11" font-weight="700" fill="#566246">Konu {cluster + 1}</text>')
        y_cursor += 18

    if cluster_midpoints:
        parts.append(f'<line x1="{root_x}" y1="{min(cluster_midpoints)}" x2="{root_x}" y2="{max(cluster_midpoints)}" stroke="#1d1b16" stroke-width="2" />')
        parts.append(f'<circle cx="{root_x}" cy="{sum(cluster_midpoints) / len(cluster_midpoints):.1f}" r="5" fill="#1d1b16" />')
    return _svg(width, height, "Dendrogram", "".join(parts))


def semantic_heatmap_png(submissions: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> bytes:
    matrix, labels = _similarity_matrix(submissions, pairs)
    fig, ax = _plt().subplots(figsize=(max(7, len(labels) * 0.65), max(5, len(labels) * 0.55)))
    im = ax.imshow(matrix, cmap="YlOrBr", vmin=0, vmax=1)
    ax.set_xticks(range(len(labels)), labels=labels, rotation=45, ha="right")
    ax.set_yticks(range(len(labels)), labels=labels)
    ax.set_title("Semantic Heatmap")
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
    matrix, labels = _similarity_matrix(submissions, pairs)
    if len(labels) >= 2:
        from sklearn.decomposition import PCA

        coords = PCA(n_components=2).fit_transform(matrix)
    else:
        coords = [[0.0, 0.0]]
    clusters = [sub.get("topic_cluster") if isinstance(sub.get("topic_cluster"), int) else 0 for sub in submissions]
    fig, ax = _plt().subplots(figsize=(7, 5))
    scatter = ax.scatter([p[0] for p in coords], [p[1] for p in coords], c=clusters, cmap="tab10", s=80)
    for (x, y), label in zip(coords, labels, strict=False):
        ax.annotate(label, (x, y), xytext=(5, 5), textcoords="offset points", fontsize=8)
    ax.set_title("Cluster Plot")
    if len(set(clusters)) > 1:
        fig.colorbar(scatter, ax=ax, fraction=0.046, pad=0.04)
    return _figure_png(fig)


def dendrogram_png(submissions: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> bytes:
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
    ax.set_title("Dendrogram")
    return _figure_png(fig)


def _similarity_matrix(submissions: list[dict[str, Any]], pairs: list[dict[str, Any]]):
    import numpy as np

    labels = [str(sub.get("student_name") or sub.get("filename") or index + 1) for index, sub in enumerate(submissions)]
    ids = {str(sub.get("id")): index for index, sub in enumerate(submissions)}
    matrix = np.eye(len(submissions), dtype=float)
    for pair in pairs:
        left = ids.get(str(pair.get("submission_a_id")))
        right = ids.get(str(pair.get("submission_b_id")))
        if left is None or right is None:
            continue
        score = pair.get("document_semantic_score") or pair.get("embedding_score") or pair.get("hybrid_score") or 0.0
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


def _group_submissions_by_cluster(submissions: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    grouped: dict[int, list[dict[str, Any]]] = {}
    for sub in submissions:
        cluster = sub.get("topic_cluster")
        if isinstance(cluster, int):
            grouped.setdefault(cluster, []).append(sub)
    return grouped


def _svg(width: int, height: int, title: str, body: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="100%" height="100%" fill="#f4efe4" />
  <text x="{width / 2:.1f}" y="30" text-anchor="middle" font-size="18" font-weight="700" fill="#1d1b16">{escape(title)}</text>
  {body}
</svg>'''


def _center_text(width: int, y: int, value: str) -> str:
    return f'<text x="{width / 2:.1f}" y="{y}" text-anchor="middle" font-size="13" fill="#1d1b16">{escape(value)}</text>'


def _heat_color(value: float) -> str:
    red = int(244 - (244 - 184) * value)
    green = int(239 - (239 - 84) * value)
    blue = int(228 - (228 - 47) * value)
    return f"rgb({red},{green},{blue})"


def _short_label(value: str, limit: int = 16) -> str:
    return value if len(value) <= limit else f"{value[: limit - 1]}…"
