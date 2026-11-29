---
name: literature-notes
description: 把学术论文 PDF 变成可核验的结构化文献笔记。按论文自身章节顺序生成摘要、论文卡片、知识点和带页码/段落锚点的证据，输出 result.json、notes.md 与校验报告。Use when a task asks to read or summarize a paper, produce structured literature notes, or fill a case output contract from a PDF.
---

# 文献总结与结构化笔记（Literature Notes）

本 Skill 把一篇论文 PDF 变成**对得上、留得住、找得回、用得上**的笔记：
- **对得上**：笔记骨架 = 论文自己的章节顺序，不用通用模板硬套；
- **留得住**：研究问题、数据、方法条件、发现、局限（含前提）都有位置；
- **找得回**：每条关键结论都带 `§章节 · p.页码 · ¶段落` 和原文引文，机器可复核；
- **用得上**：统一字段的论文卡片 + 去重后的知识点表，可检索、可跨论文比较、可复用。

## 硬规则（违反任何一条都算失败）

1. **先抽取，后写作。** 不得凭记忆或常识写论文内容；所有事实必须来自 `work/digest.md`（由 PDF 抽取）。
2. **章节顺序照抄论文。** `sections[]` 必须覆盖 `prepare.json` 里的章节，顺序一致；不得合并、重排或发明章节。
3. **每条关键结论必须挂证据。** `evidence[]` 的 `quote` 必须是论文原文（可从 digest 复制），并给 `sid`/`pid`；不要自己编页码。
4. **不编造数字、图表号、作者、年份。** 抽取不到就写 `null` 或"未报告"，并在 `uncertainty[]` 说明。
5. **局限必须写前提。** 例如"仅在 WMT14 英德/英法上验证"，而不是空泛的"数据有限"。
6. **合同字段一个不能少。** `case.json` 的 `output_contract` 字段全部出现在 `result.json`；缺失要显式 `null` 并说明原因。
   合同里若有本文件没列出的字段（如 `keywords`、`research_gaps`），在 draft 顶层用**同名字段**提供，
   `finalize` 会原样并入 `result.json`；程序只对已知字段做别名映射。
7. **语言跟随任务。** `task.md`/case 是中文就用中文写笔记（术语可保留英文原词）。
8. **状态诚实。** 抽取失败、章节缺失、引文无法核验，都要在 `status`/`uncertainty`/`verification` 里体现。
9. **不要重复跑抽取。** 一次 `prepare` 足够；改笔记只重跑 `finalize`。
10. **预算意识。** 目标 ≤10 次模型请求：读 case/task 1 次、读 digest 1 次、写 draft 1 次、finalize 1 次、复核 1 次。
11. **答题优先。** `task.md`（或 case 里的问题清单）问到的每个问题，都必须在 `answers[]` 里有独立条目（`question` 原样照抄、`answer` 直接回答、`evidence[]` 挂原文）；问题没答完，笔记写得再好也算任务未完成。
12. **不要交预写答案。** 提交物是本 Skill 本身；示例论文的笔记只用于说明格式，不能冒充当前案例的产物。每个案例都必须现跑 `prepare → draft → finalize`。

## 工作流

设 Skill 根目录为 `SKILL_DIR`（即本 SKILL.md 所在目录，通常 `/skills/weekly-skill`），
工作目录 `/app/work`，输出目录 `/app/output`，案例文件 `/input/case.json`。

### Step 1 — 抽取与定位（1 次命令）

```bash
python3 "$SKILL_DIR/scripts/pipeline.py" prepare \
  --case /input/case.json --work /app/work
# PDF 不在 /input 下时显式给：--pdf /path/paper.pdf
```

产出（都在 `/app/work`）：
- `prepare.json`：抽取器、页数、章节表、语言、`contract_fields`、`task_md`、警告；
- `digest.md`：**只读这个**。每段前的 `[S2-P3]` 是锚点 ID（`sid`/`pid`）；预算已按章节类型加权
  （摘要/方法/结果节给得多，参考文献/致谢给得少），末尾 `## Captions` 含表格数据行与图注正文；
- `sections.json`：完整章节与段落（很大，不要整读）；
- `meta.json`：标题、作者、页数、抽取器。

先看 `prepare.json` 的 `contract_fields` 和 `task_md`，确认要交付什么、有没有指定问题。

### Step 2 — 写语义草稿（1 次模型请求）

创建 `/app/work/notes_draft.json`。**只写语义，不写坐标**；`quote` 从 digest 原样复制。

```json
{
  "status": "complete",
  "summary": "3–6 句：问题、方法、数据、主要结果、边界。",
  "card": {
    "research_question": "论文要回答的问题（1–2 句）",
    "motivation": "为什么这个问题重要/现有方法缺什么",
    "data": "数据集、规模、语言、划分；未报告写 NOT_REPORTED",
    "methods": "方法要点与关键设计（可列 3–5 条）",
    "conditions": "成立前提：模型规模、训练预算、任务/语言、假设",
    "findings": ["带数字的主要发现 1", "发现 2"],
    "contributions": ["贡献 1", "贡献 2"],
    "limitations": ["作者承认的局限", "你从实验设计看出的局限（标明推断）"]
  },
  "sections": [
    {
      "sid": "S2",
      "summary": "本节 2–4 句，按本节论证顺序。",
      "key_points": [
        {"text": "结论/机制/数字（一句话）",
         "evidence": [{"sid": "S2", "pid": "S2-P1", "quote": "原文句子，≤200 字符"}]}
      ]
    }
  ],
  "knowledge_points": [
    {"term": "multi-head attention", "type": "method",
     "definition": "一句话定义；缩写给出全称",
     "aliases": ["MHA"], "sid": "S6",
     "evidence": [{"sid": "S6", "pid": "S6-P2", "quote": "原文定义句"}]}
  ],
  "limitations": ["含前提的局限 1"],
  "uncertainty": ["抽取或推断上的不确定 1"],
  "answers": [{"question": "task.md 里的问题", "answer": "回答", "evidence": []}],
  "sources": ["paper.pdf"],
  "changes": ["初稿"]
}
```

写 `sections[]` 时逐节处理：每节至少 1 条 `key_points`；确实无内容的节（如只有一句过渡）可只写 `summary`，
`finalize` 会把它标成 `partial`，不要为了凑数编造。

**先答题。** 打开 `prepare.json` 的 `task_md`：里面每个问题都要在 `answers[]` 出现一次，
`question` 用原文措辞，`answer` 先给结论再给依据（数字/条件/页码），`evidence[]` 指向支撑段落。
没问题清单时才留空数组。

**每节摘要要具体。** 好："编码器 6 层、解码器 6 层，d_model=512，8 头注意力，FFN 维度 2048（S5）。"
坏："本节介绍了模型结构。"——判分看的是可核对的事实，不是复述标题。
**方法/结果/实验节的 `summary` 必须含 ≥1 个数字、专名或条件**（如 BLEU/参数量/数据集名）；写完自查一遍，
凡是"介绍了/讨论了/研究了"开头而没有具体事实的句子，回 digest 找一个数字或机制补上。
**表格与图注是重点证据**：digest 的 `## Captions` 已把表格数据行、图注正文抓进来（含跨页上下文），
结果节的数字优先从这里取 quote，并在 `text` 里写明 `Table N`/`Figure N`。

**预算不足时的降级顺序（先骨架，后血肉）。** 先保证 `answers[]` 全部答完 + 每节一句 `summary` + `card` 七字段骨架，
把它们落盘为一个可交付的 `notes_draft.json`；**跑一次 `finalize` 拿到可用的 `result.json`**。
若还有预算，再按「方法/结果/结论节的 `key_points` → 引言/相关工作的 `key_points` → 知识点」的顺序逐节补细，
每次补完重跑 `finalize`。宁可交一份骨架完整、证据已核验的笔记，不要交一份写了一半、没跑完 `finalize` 的半成品。

### Step 3 — 合并、核验、渲染（1 次命令）

```bash
python3 "$SKILL_DIR/scripts/pipeline.py" finalize \
  --work /app/work --draft /app/work/notes_draft.json --output /app/output
```

它会：
- 校验每个 `quote` 是否真的出现在 `sid/pid` 段落里（NFKC、空格、断词归一）；
- 找不到时尝试裁剪修复，记录 `repaired: true` 与 `original`；仍失败标 `verified: false`；
- 检查 `output_contract` 覆盖率；
- 生成 `result.json`、`notes.md`、`verification.json`（三者均为 UTF-8 文本）。

看命令输出的 `anchors`、`contract` 两个比值。**目标：anchors ≥95%，contract 100%。**

### Step 4 — 复核（1 次模型请求，只读小文件）

```bash
python3 "$SKILL_DIR/scripts/pipeline.py" verify --result /app/output/result.json
```

然后只读 `verification.json` 的 `unverified` 与 `contract_missing`：
- 未核验引文：从 digest 找原句替换，或降级为 `check_type:"unverified"` 并在 `uncertainty` 说明；
- 缺合同字段：回到 draft 补，重跑 `finalize`；
- 检查 `result.json.status` 是否与实际完成度一致（complete / partial / blocked）。

### Step 5 — 交付

`/app/output` 至少包含：`result.json`、`notes.md`、`verification.json`。
- **输出目录只放 UTF-8 文本**（`.json`/`.md`/`.txt`）；不要生成 `preview.png`、PDF、zip 等二进制文件——平台预检会把非文本文件判为 `unsupported Skill resource` 并整包拒绝。需要章节覆盖预览时，仅在本地排错时加 `--preview`。
- **输出根目录必须放一份 `SKILL.md` 副本**（本 Skill 的 `SKILL.md` 原样复制，含 YAML frontmatter）。平台预检会检查提交包的 `outputs/` 与 `results/` 顶层是否有 `SKILL.md`，缺失即报「缺少顶层 SKILL.md 文件」并整包拒绝、不进沙箱；打包装箱可运行 `scripts/package_outputs.py --results <结果目录> --skill SKILL.md --out <打包目录>`，它会顺带校验纯文本与体积上限。
`result.json` 必须含：`case_id`、`status`、`summary`、`card`、`sections`、`knowledge_points`、
`limitations`、`uncertainty`、`sources`、`verification`、`contract_check`、`change_log`、`artifacts`。

## 降级路径（必须按此处理，不要硬编）

| 情况 | `prepare` 的表现 | 你该怎么做 |
|---|---|---|
| 扫描件/无文本层 | `status:"blocked"` 或页文本极少 | 环境有 OCR 工具时先 `pdftoppm -png -r 150` 渲染再 OCR，把 OCR 文本按页拼回后走后续流程并标注"经 OCR，可能含识别误差"；无 OCR 则 `status:"blocked"`，写明"无文本层，需 OCR"，不要猜内容 |
| 只有 pypdf/stdlib | `extractor` 字段不同、`warnings` 提示版式可能不准 | 引文仍以 PDF 原文为准；页码不可靠时在 `uncertainty` 说明 |
| 无书签/章节识别弱 | `heading_from:"heuristic"` 或 `"none"` | 按识别出的章节写；如明显错误，用 `pseudo_section` 说明，不要重排 |
| 双栏串行 | 已按栏重排；仍异常时 `warnings` 提示 | 核对 digest 句子是否连续；断裂处在 `uncertainty` 标注 |
| 非英文论文 | `language:"zh"` 等 | 笔记用任务语言，术语保留原文并给译名 |
| 超长论文（>200 页） | `--max-pages` 默认 200，只覆盖前 200 页 | 正文结论几乎都在 200 页内；确需超出的部分在 `uncertainty` 写明"仅覆盖前 N 页"，并优先补 `answers[]` 里问到的部分 |

## 输出质量自检（提交前）

- [ ] `sections[]` 顺序 = 论文顺序，且覆盖摘要/引言/方法/实验/结果/结论等主要章节；
- [ ] 每节 `summary` 能独立读懂，且不是摘要的复制粘贴；
- [ ] 关键数字（BLEU/accuracy/数据规模）与原文一致，且每条有 quote；
- [ ] 论文卡片 7 个字段齐全，`conditions` 写清成立前提；
- [ ] 知识点去重（同一概念不同缩写合并，`aliases` 记录）；
- [ ] `limitations` 至少 2 条，其中至少 1 条是"作者未讨论但设计上可推断"的（标 `推断`）；
- [ ] `uncertainty` 列出所有未核验/抽取异常；
- [ ] `task.md` 的每个问题都在 `answers[]` 里，且答案能在 `evidence[]` 找到原文；
- [ ] 每节 `summary` 至少含 1 个可核对的具体信息（数字/名称/条件），不是"介绍了…"式空话；
- [ ] `verification.anchor_rate ≥ 0.95`，`contract_check` 无 `present:false`；
- [ ] `result.json` 可被 `json.load` 解析，`case_id` 与输入一致。

## 参考文件

- `reference/field_dictionary.md`：字段定义、正反例、NOT_REPORTED 用法
- `reference/anchors.md`：锚点粒度、引文规范、修复规则、页码可信度
- `reference/quality_checklist.md`：12 项检查的判定标准
- `reference/troubleshooting.md`：按症状排查（空文本/串栏/章节错/合同不匹配）
- `templates/notes_draft.schema.json`：草稿 JSON Schema
- `templates/result.template.json`：`result.json` 完整骨架
- `examples/`：最小 case 与草稿示例，照此格式写（完整的两篇真实论文产物见仓库 `demo/`，仅作格式参考）
- `README.md` / `SELF_EVAL.md`：设计说明与本地实测记录
