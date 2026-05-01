# UI Update Recommendations

## Context

CopyGuard is a local-first Turkish plagiarism detection tool for university assignments. The current UI is functionally strong: it supports course and assignment management, file uploads, multiple analysis modes, pair review, reports, settings, and provider/model configuration in one SPA-style page.

The main design opportunity is not a full visual rebrand. The existing `paper`, `parchment`, `ink`, `ember`, `moss`, and `brass` palette already gives the product a distinctive academic/case-file tone. The best update is to make the workflow clearer, reduce settings density, and make review/triage feel more like the primary job of the product.

## Recommended Direction

Use an "academic evidence desk" direction:

- Keep the warm document palette and restrained typography.
- Make analysis progress and review status more legible.
- Treat suspicious pairs as evidence to triage, not generic list rows.
- Prefer structured disclosure over adding more panels.
- Keep UI text in Turkish, except provider/model names and common API terms.

## Priority 1: Reshape The Main Workflow

Recommended skill: `/shape` or `/layout`.

The main workflow should be visible as a compact status rail:

1. `Ders seç`
2. `Ödev seç`
3. `Dosya yükle`
4. `Analiz başlat`
5. `Şüpheli çiftleri incele`
6. `Rapor al`

### Why

The app currently has the right features, but users infer the process from separate panels and sidebar state. A workflow rail makes the next action obvious, especially for first-time users and during interrupted analysis sessions.

### Implementation Notes

- Place the rail at the top of the main content area only while the selected course or assignment still has unfinished onboarding steps.
- Hide completed steps instead of repeating the full workflow.
- Hide the whole rail once the relevant course/assignment has completed the tutorial path.
- Derive step state from existing data:
  - course selected
  - assignment selected
  - submission count >= 2
  - analysis status / run count
  - pair count / run count
  - completed runs for reporting
- Keep the rail read-only. It should orient and reassure, not introduce a second navigation model.
- Use existing tokens and visual language: `ink`, `moss`, `ember`, `brass`, `paper`, `parchment`.

### Expected UX Improvement

- Lower cognitive load.
- Clearer next action.
- Better sense of progress.
- Fewer users wondering whether they need to upload, analyze, inspect, or export next.

## Priority 2: Split Settings Into Tabs

Recommended skill: `/distill`, then `/polish`.

The settings modal is increasingly dense after provider/model support. It should become tabbed so users can focus on one category at a time.

Recommended tabs:

- `LLM`
- `Model`
- `Eşikler`
- `Skor`
- `Yerel`
- `Gelişmiş`

### Suggested Grouping

`LLM`:

- Provider presets: OpenRouter, OpenAI, Claude, Gemini.
- Custom OpenAI and Custom Anthropic entries.
- API base URL.
- API key status.

`Model`:

- Manual model name entry.
- Fetch model list.
- Searchable bounded model picker.
- Model source lock info when `.env` controls the value.

`Eşikler`:

- MinHash Jaccard.
- Embedding cosine.
- LLM trigger thresholds.
- Section n-gram.
- TF-IDF cosine.

`Skor`:

- Risk score weights.
- Low/high threshold values.

`Yerel`:

- Local embedding model.
- Sentence-transformers explanation.

`Gelişmiş`:

- Max token.
- Temperature.
- Full AI character limit.
- Topic clustering settings.

### Why

The current modal shows provider selection, model discovery, API base, API key status, token settings, temperature, embedding, thresholds, scoring weights, and clustering in one scroll. Tabs make the modal feel intentionally organized and reduce accidental edits.

### Implementation Notes

- Keep one save action at the bottom.
- Do not split settings into separate API calls.
- Preserve `.env` lock indicators.
- Keep searchable model selection in the modal, not as a native select/datalist.
- Use Turkish tab labels and concise helper copy.

## Priority 3: Make Review/Triage The Hero

Recommended skill: `/layout` and `/clarify`.

The highest-value moment is deciding which pairs require attention. The `Şüpheli çiftler` section should eventually become a stronger review queue.

Suggested improvements:

- Surface high-risk count and unreviewed count at the top.
- Make filters more compact and scan-friendly.
- Emphasize the strongest evidence per pair: exact overlap, semantic score, TF-IDF, section match, AI explanation.
- Make reviewed/flagged state feel like a workflow outcome, not only row metadata.

## Priority 4: Improve Mobile And Touch Behavior

Recommended skill: `/adapt`.

Focus areas:

- Sidebar behavior on mobile.
- Touch target sizes for icon-only buttons.
- Pair review modal on narrow screens.
- Settings modal height and tab scrolling.
- Hidden hover-only edit/delete actions.

## Priority 5: Clean Up Microcopy

Recommended skill: `/clarify`.

Copy should follow the repository convention: UI text in Turkish, code/docstrings/commit messages in English.

Examples to standardize:

- `Health` -> `Durum`
- `Select Provider` -> `Sağlayıcı seç`
- `Custom` -> `Özel`
- `Context` -> `Bağlam`

## Priority 6: Final Polish And Audit

Recommended skills: `/polish`, then `/audit`.

After layout and settings changes:

- Check focus states.
- Check keyboard navigation for modals and tab buttons.
- Check contrast of muted helper text.
- Check mobile and narrow modal layouts.
- Check loading/error states for provider model fetching.
- Re-run lint, build, and targeted tests.

## Implementation Sequence

1. Add the workflow/status rail.
2. Split settings into tabs.
3. Improve suspicious-pair review hierarchy.
4. Adapt mobile/touch behavior.
5. Clarify copy.
6. Polish and audit.

## Applied In This Pass

This document was created before applying the recommended updates:

1. Main workflow/status rail. **Applied** — only shows unfinished steps, hides when done.
2. Tabbed settings modal. **Applied** — LLM, Model, Eşikler, Skor, Yerel, Gelişmiş tabs.
3. Review/triage hero. **Applied** — İnceleme kuyruğu with progress bar and quick-filter cards.
4. Mobile/touch adaptation. **Applied** — visible edit/delete on touch, larger tap targets, modal positioning.
5. Copy cleanup. **Applied** — Turkish UI labels standardized.
6. Polish and audit. **Applied** — sticky settings tab bar, ARIA `role="tablist"`/`role="tab"` on both tab systems, assignment workspace split into Hazırlık/Dosyalar/İnceleme/Raporlar tabs, Hybrid Fast AI-off by default.

## Remaining Backlog

- Provider-specific connection diagnostics beyond `test-llm`.
- Gemini native API adapter if OpenAI-compatible path proves insufficient.
- Advanced keyboard shortcuts for power users.
- Deeper pair-card evidence visualization.
