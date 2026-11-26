# 故障排查 / Troubleshooting

按症状查。命令都在 Skill 根目录执行（`SKILL_DIR`）。

## 1. `prepare` 返回 `status:"blocked"` 或 `no PDF found`

- 确认 PDF 在 `/input` 下；否则 `--pdf /path/file.pdf`；
- 若是扫描件（无文本层）：不要 OCR 猜内容。`status:"blocked"`，`uncertainty` 写"PDF 无文本层，需 OCR"。
  如果环境有 OCR 工具（`ocr-tool`/tesseract），先 OCR 成文本再 `--pdf` 指向文本不可行——改为手工把 OCR 文本
  存成 `.txt` 并让 `prepare` 支持（当前版本仅 PDF；可直接读 txt 作为 digest 来源，需在 uncertainty 说明）。

## 2. 抽取到了文字，但章节明显错乱

看 `prepare.json.sections[].heading_from`：

- `toc`：PDF 书签最可靠；若标题重复（如两个 "Experiments"），以 `sid` 顺序为准；
- `heuristic`：编号/字号启发式，可能把 "Figure 1" 之类当标题；人工核对 digest 的 `##` 行；
- `none`：整篇一段。此时 `sections.json` 只有 `Full text`，笔记应按摘要/引言/方法/结果/结论
  **人工切分**并写进 draft（`sid` 用 `S1`，`pid` 用 `S1-Pn`）——但不要伪造页码。

## 3. 双栏论文句子断裂/串行

- 本管线用"全宽块分带 + 左右栏排序"；若仍串行，`warnings` 会提示 `pymupdf`/`pdftotext`；
- 特征：句子在一半处接上另一栏内容。处理：引文只取完整句；在 `uncertainty` 标注"抽取器版式风险"；
- 不要为了修复而重排章节顺序。

## 4. 引文总是 `verified:false`

- 检查是否改写了原文（时态、单复数、同义词）→ 从 digest 原样复制；
- 检查 `pid` 是否指错段（quote 在该节别的段落）→ 不写 `pid`，让校验器全节搜索；
- 检查 PDF 是否有连字符断行 → 校验器已归一，仍失败说明引文跨段；
- 数学符号/公式里的字符常被抽取成乱码 → 避开公式，改引文字说明。

## 5. `contract` 覆盖不足

- `prepare.json.contract_fields` 为空：说明 case 的 `output_contract` 是自由文本或字段名不同；
  读 `task.md` 确认要求，按 `result.template.json` 全字段交付，并在 `contract_check` 说明映射；
- 字段名大小写/下划线不同：`finalize` 用 `ALIASES` 映射（`paper_card`→`card` 等）；未知字段会显式置
  `null` 并在 `uncertainty` 记录，不要静默丢弃。

## 6. `finalize` 报错

- `draft not found`：`--draft` 路径错；默认 `/app/work/notes_draft.json`；
- JSON 解析失败：draft 里有尾逗号/中文引号；用 `python -m json.tool` 检查；
- `KeyError sid`：draft 里的 `sid` 不在 `sections.json`；先看 `prepare.json` 的 sid 列表。

## 7. 输出太大 / token 不够

- 不要读 `sections.json`；只读 `digest.md`（默认 ~24K 字符，可用 `--budget-chars 18000` 收紧）；
- 超长论文用 `--max-pages 40`，并在 `uncertainty` 写明覆盖范围；
- 每个 `key_points` 控制在 1–2 条/段，别把整节复述一遍。
