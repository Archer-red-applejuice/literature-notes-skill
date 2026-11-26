# 锚点规范 / Anchors

## 为什么需要锚点

笔记要"找得回"：读者能凭 `§章节 · p.页码 · ¶段落` 回到 PDF 核对。锚点由三部分组成：

```json
{"sid": "S6", "pid": "S6-P2", "page": 4, "quote": "原文句子", "verified": true}
```

- `sid`：章节 ID，来自 `prepare` 的 `sections.json`，顺序即论文顺序；
- `pid`：段落 ID（`S6-P2` = 第 6 节第 2 段）；
- `page`：PDF 物理页码（从 1 开始，不是论文印刷页码）；
- `quote`：可核验的原文片段。

## 引文规则

1. **原样复制**：从 `digest.md` 复制，不要改写、翻译、补标点；引文里的 `-` 断行由校验器归一。
2. **长度**：40–200 字符；至少一个完整命题，避免只引 "we propose"。
3. **一条断言一条引文**：不要把两段话拼成一条 quote。
4. **数字必须同源**：`key_points.text` 里的 28.4 BLEU 必须出现在 quote 里；否则校验器无法替你发现矛盾。
5. **图表引用**：写 `Figure 1` / `Table 2` 时，尽量在同一节找图注原文（digest 末尾的 `## Captions`）。

## 校验与修复

`finalize` 对每条 quote：
1. 归一化（NFKC、ligature、空白折叠、去掉行尾连字符）；
2. 在指定 `sid/pid` 段落中做子串匹配 → `verified: true, check_type: machine-verified`；
3. 未命中时用 `SequenceMatcher` 找最长匹配块，若 ≥ `max(24, 55% 引文长度)`，
   截取该块作为 `quote`，记 `repaired: true` 与原 `original` → `machine-repaired`；
4. 仍失败 → `verified: false`，`reason` 写明；`verify` 会单独列出。

**不要为了避免失败而缩短到 3–5 个词**：短引文容易误命中，反而降低可信度。

## 页码可信度

- PyMuPDF/pypdf：页码 = PDF 页序，可靠；论文印刷页码可能偏移（封面、arXiv 页），`paper.pages` 给总页数。
- pdftotext/stdlib 兜底：版式可能错位，页码仍按页序，但段落顺序可能串栏；此时在 `uncertainty` 写
  "使用 <extractor> 抽取，段落顺序/页码可能偏移"。
- 若摘要、参考文献混入正文：以 `sections.json` 的 `heading_from` 判断（`toc` 最可靠，`heuristic` 次之，`none` 最弱）。

## 常见错误

| 错误 | 后果 | 修正 |
|---|---|---|
| 改写引文（换词/换时态） | 校验失败或错误修复 | 从 digest 复制原句 |
| quote 跨两段 | 匹配失败 | 只取一段内的句子 |
| 手写页码 | 与实际不符 | 让 finalize 填 |
| 用摘要句证明方法细节 | 语义错位 | 到方法节找原句 |
| 同一引文挂多条不同断言 | 无法逐条核验 | 一条断言一条引文 |
