# Demo outputs

Two real papers were processed end-to-end with `scripts/pipeline.py`. The PDFs
are **not** redistributed (arXiv license); download them and re-run the same
commands to reproduce.

## Papers

| Case | Paper | Download |
|---|---|---|
| `case_attention.json` | Attention Is All You Need (2017) | https://arxiv.org/abs/1706.03762 |
| `case_rag.json` | Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks (2020) | https://arxiv.org/abs/2005.11401 |

## Reproduce

```bash
mkdir -p /tmp/demo && cd /tmp/demo
curl -L -o attention.pdf https://arxiv.org/pdf/1706.03762
cp <repo>/demo/case_attention.json .
python3 <repo>/scripts/pipeline.py prepare --case case_attention.json --work work
# write work/notes_draft.json (see <repo>/examples/ for the shape)
python3 <repo>/scripts/pipeline.py finalize --work work --draft work/notes_draft.json \
    --output out --case case_attention.json
python3 <repo>/scripts/pipeline.py verify --result out/result.json   # exit 0
```

The draft used for these results is not shipped (it is the model-written part);
the committed `result.json` / `notes.md` / `verification.json` / `preview.png` (repo demo only)
are the exact outputs of that run, so you can compare your draft against them.

## Results

| | Attention | RAG |
|---|---|---|
| Pages | 15 (two-column) | 19 (single-column) |
| Sections | 20 (19 complete) | 21 (20 complete) |
| Anchors verified | 43/43 | 31/31 |
| Contract covered | 9/9 | 9/9 |

`partial` sections are ones where the paper has no prose body (e.g. Results
that starts directly at "6.1"); they are marked rather than filled in.
