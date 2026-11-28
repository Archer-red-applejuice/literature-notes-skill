# literature-notes

**Turn a paper PDF into structured, verifiable literature notes.**

Section order follows the paper itself; every key finding carries an anchor
(`§section · p.page · ¶paragraph`) plus the verbatim quote it came from, and the
pipeline emits a uniform paper card, a deduplicated knowledge table, and a
machine-checkable verification report.

**Repository:** <https://github.com/Archer-red-applejuice/literature-notes-skill>

[![CI](https://github.com/Archer-red-applejuice/literature-notes-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/Archer-red-applejuice/literature-notes-skill/actions/workflows/ci.yml)
![tests](https://img.shields.io/badge/tests-16%20passed-brightgreen)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

![Coverage preview](demo/attention/preview.png)

<sub>Preview generated with `--preview`; repository demo only — the submitted skill bundle is text-only.</sub>

## Why

| Design | Problem it solves | Cost |
|---|---|---|
| `prepare` extracts a `digest.md`; the model writes only a semantic `notes_draft.json`; `finalize` merges | Page numbers and anchors are filled by code, not guessed by the model | One extra command; saves tokens and prevents fabricated pages |
| Section skeleton comes from the PDF's own outline/headings, not a template | Notes follow the paper's argument order, not a generic one | Heuristic headings on unbookmarked PDFs; `heading_from` records which |
| Every quote is re-located in the source (exact → page-noise → loose → fuzzy repair) | Anchors are machine-verifiable instead of model-asserted | Repaired quotes are rewritten; `repaired: true` is explicit |
| Contract aliasing + explicit `null` + `contract_check` | Different cases require different output fields | Unknown fields are passed through; `uncertainty` must explain gaps |
| Pure-stdlib fallbacks (PyMuPDF → pypdf → pdftotext → stdlib) | Evaluation sandboxes may not have PyMuPDF | Fallback layout/headings can be less accurate; `warnings` say so |
| Self-drawn PNG preview (pure zlib, no matplotlib) | Coverage figure without third-party plotting deps | ASCII bitmap font only; CJK titles are not drawn |

## Quickstart

```bash
# 1) Extract, split into sections, build the reading digest.
#    Finds paper.pdf next to case.json or under /input.
python3 scripts/pipeline.py prepare --case case.json --work work

# 2) The model reads work/digest.md and writes work/notes_draft.json
#    (schema: templates/notes_draft.schema.json; example: examples/).

# 3) Verify quotes, attach page/paragraph anchors, check the output contract.
python3 scripts/pipeline.py finalize --work work --draft work/notes_draft.json \
    --output out --case case.json

# 4) Re-run verification independently (exit 0 = ok, 2 = anchors/contract gap).
python3 scripts/pipeline.py verify --result out/result.json
```

Outputs: `out/result.json` (contract fields, sections, knowledge points,
limitations, uncertainty, verification, change log), `out/notes.md`
(human-readable), `out/verification.json`; add `--preview` for a local `out/preview.png`.

## Output contract

`case.json` may declare `output_contract.required`. Known fields are mapped
through aliases (`abstract` → `summary`, `paper_card` → `card`,
`section_notes` → `sections`, `concepts` → `knowledge_points`,
`notes` → `notes_markdown`, …). Any other contract field is taken verbatim from
the top level of the draft, so a case can ask for `keywords` or
`research_gaps` without changing the pipeline. Missing fields are written as
`null` **and** listed in `uncertainty` — never silently invented.

## Measured evidence

| Paper | Input | Sections | Anchors | Contract |
|---|---|---|---|---|
| Attention Is All You Need (arXiv 1706.03762, two-column) | 15 pages | 20 (19 complete) | 43/43 | 9/9 |
| Retrieval-Augmented Generation (arXiv 2005.11401, single-column) | 19 pages | 21 (20 complete) | 31/31 | 9/9 |

`complete` vs `partial`: a section is `partial` when the paper has no prose body
for it (e.g. "Results" that jumps straight to "6.1"). That is fidelity to the
source, not an omission.

Also covered by tests: alias and custom contract fields, evaluator-style layout
(`skills/<name>/` + `input/`), no-text-layer PDF → `blocked` + exit 3 (no
fabrication).

## Repository layout

```
SKILL.md                 skill entry point (YAML frontmatter + workflow)
scripts/pipeline.py      deterministic pipeline: prepare / finalize / verify / selftest
scripts/package_outputs.py  merge results + top-level SKILL.md into a submission dir
reference/               field dictionary, anchor rules, quality checklist, troubleshooting
templates/               notes-draft JSON schema and result skeleton
examples/                minimal case and draft
demo/                    two real papers: case contract + generated notes and figures
tests/                   stdlib unittest suite
.github/workflows/       CI (py3.11 and 3.13)
```

### Playground bundle layout

When submitting to Bohrium Playground, `playground submit --outputs DIR` copies `DIR`
verbatim into **both** `outputs/` and `results/` of the ARM bundle. The platform precheck
requires a top-level `SKILL.md` in the submitted directory and rejects any non-text file
as an `unsupported Skill resource`, so build the directory instead of hand-picking files:

```bash
python scripts/package_outputs.py --results results --skill SKILL.md --out pack
playground submit --challenge-id <id> --outputs pack --skill . --trace trace.jsonl
```

The script refuses non-text files and enforces the documented limits (≤50 files,
≤500KB each, ≤2MB total), so a failed precheck is caught locally.


## Requirements

Python 3.10+. Optional: `pymupdf` (best extraction). Without it, pypdf /
`pdftotext` / a stdlib PDF reader are tried in order.

## Limitations

- Scanned PDFs without a text layer are reported as `blocked` — OCR is out of
  scope in this version.
- Extraction is capped at 80 pages by default (`--max-pages`).
- Two-column reading order is heuristic; full-width tables/figures can shift
  paragraph order.
- Latin-script papers are well tested; a real Chinese journal PDF has not been
  validated end-to-end (the CJK cleaning path exists and is unit-tested).
- Anchor repair compares text; for math-heavy passages a repaired quote may
  differ slightly in notation from the PDF glyphs.

## 中文速览

`prepare` 抽 PDF、按原文分节、生成阅读摘要；模型只写语义草稿（章节摘要、要点、
知识点、局限）；`finalize` 把每条引文回查原文，补上 `§章节 · p.页码 · ¶段落` 锚点，
检查输出合同，生成 `result.json` / `notes.md` / 预览图；`verify` 可独立复核。
两组真实论文实测：Attention 20 节、锚点 43/43；RAG 21 节、锚点 31/31；无文本层
PDF 会明确 `blocked`，不编造内容。

## License

MIT — see [LICENSE](LICENSE). Demo notes quote 1–3 sentence excerpts from the
two arXiv papers for anchor demonstration; the PDFs themselves are not
redistributed (links in [demo/README.md](demo/README.md)).
