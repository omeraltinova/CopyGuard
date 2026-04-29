from backend.api.reports import (
    cluster_plot_svg,
    cluster_plot_png,
    dendrogram_svg,
    dendrogram_png,
    pairs_csv,
    pairs_html_report,
    semantic_heatmap_svg,
    semantic_heatmap_png,
    topic_distribution_png,
    topic_distribution_svg,
    visual_table_report,
)


def test_pairs_csv_contains_risk_and_scores() -> None:
    content = pairs_csv(
        [
            {
                "risk_band": "high",
                "hybrid_score": 0.82,
                "submission_a_name": "A",
                "submission_b_name": "B",
                "minhash_score": 0.5,
            }
        ]
    )

    assert "risk_band,hybrid_score" in content
    assert "high,0.82" in content


def test_pairs_html_report_escapes_content() -> None:
    html = pairs_html_report(
        {"title": "<Ödev>"},
        [
            {
                "risk_band": "medium",
                "hybrid_score": 0.5,
                "submission_a_name": "A<script>",
                "submission_b_name": "B",
            }
        ],
    )

    assert "&lt;Ödev&gt;" in html
    assert "A<script>" not in html
    assert "A\\u003cscript\\u003e" in html


def test_pairs_html_report_includes_filters_and_sort_metadata() -> None:
    html = pairs_html_report(
        {"title": "Ödev"},
        [
            {
                "risk_band": "high",
                "hybrid_score": 0.82,
                "submission_a_name": "Ayşe",
                "submission_b_name": "Mehmet",
                "flagged": True,
                "reviewed": False,
            }
        ],
    )

    assert 'id="risk-filter"' in html
    assert 'id="report-data"' in html
    assert 'id="page-size"' in html
    assert 'data-sort="risk"' in html
    assert 'data-sort="score"' in html
    assert '"risk":"high"' in html
    assert '"score":0.82' in html
    assert '"flagged":true' in html
    assert "replaceChildren" in html


def test_semantic_heatmap_svg_contains_svg_and_labels() -> None:
    svg = semantic_heatmap_svg(
        [
            {"id": "a", "student_name": "Ayşe"},
            {"id": "b", "student_name": "Mehmet"},
        ],
        [{"submission_a_id": "a", "submission_b_id": "b", "embedding_score": 0.75}],
    )

    assert svg.startswith("<svg")
    assert "Semantic Heatmap" in svg
    assert "Ayşe" in svg
    assert 'text-anchor="middle"' in svg


def test_topic_distribution_svg_contains_cluster_counts() -> None:
    svg = topic_distribution_svg(
        [
            {"topic_cluster": 0, "topic_keywords": ["yapay", "zeka"]},
            {"topic_cluster": 0, "topic_keywords": ["yapay", "zeka"]},
            {"topic_cluster": 1, "topic_keywords": ["iklim"]},
        ]
    )

    assert svg.startswith("<svg")
    assert "Konu 1" in svg
    assert "2 belge" in svg


def test_cluster_plot_and_dendrogram_svg_render_topics() -> None:
    submissions = [
        {"topic_cluster": 0, "student_name": "Ayşe"},
        {"topic_cluster": 1, "student_name": "Mehmet"},
    ]

    assert "Cluster Plot" in cluster_plot_svg(submissions)
    assert "Dendrogram" in dendrogram_svg(submissions)


def test_png_visual_reports_return_png_bytes() -> None:
    submissions = [
        {"id": "a", "topic_cluster": 0, "student_name": "Ayşe"},
        {"id": "b", "topic_cluster": 1, "student_name": "Mehmet"},
    ]
    pairs = [{"submission_a_id": "a", "submission_b_id": "b", "document_semantic_score": 0.75}]

    for content in (
        semantic_heatmap_png(submissions, pairs),
        topic_distribution_png(submissions),
        cluster_plot_png(submissions, pairs),
        dendrogram_png(submissions, pairs),
    ):
        assert content.startswith(b"\x89PNG")


def test_large_visuals_are_limited_and_table_html_is_paginated() -> None:
    submissions = [
        {
            "id": str(index),
            "student_name": f"Öğrenci {index}",
            "filename": f"odev-{index}.txt",
            "topic_cluster": index % 4,
            "topic_keywords": ["yapay", "zeka"],
        }
        for index in range(100)
    ]
    pairs = [
        {
            "submission_a_id": str(index),
            "submission_b_id": str(index + 1),
            "submission_a_name": f"Öğrenci {index}",
            "submission_b_name": f"Öğrenci {index + 1}",
            "hybrid_score": 0.75,
            "document_semantic_score": 0.7,
            "risk_band": "high",
        }
        for index in range(99)
    ]

    svg = semantic_heatmap_svg(submissions, pairs)
    html = visual_table_report({"title": "Ödev"}, submissions, pairs, "semantic-heatmap")

    assert "80/100 belge" in svg
    assert 'id="visual-table-data"' in html
    assert 'id="visual-page-size"' in html
    assert "replaceChildren" in html
    assert '"cells":["Yüksek"' in html
