# 字段字典 / Field dictionary

`result.json` 的顶层字段与 `notes_draft.json` 的写法。所有字段名保持英文，内容语言跟随任务。

## 顶层

| 字段 | 必需 | 含义 | 判定标准 |
|---|---|---|---|
| `case_id` | 是 | 案例 ID，与 `case.json` 一致 | 字符串完全一致 |
| `status` | 是 | `complete` / `partial` / `blocked` | 与完成度一致；无文本层必须 `blocked` |
| `summary` | 是 | 全文摘要 3–6 句 | 含问题、方法、数据、主结果、边界；非章节拼接 |
| `paper` | 是 | 标题/作者/年份/页数/PDF/DOI/URL | 抽取值，缺失为 `""`/`null` |
| `card` | 是 | 论文卡片，见下 | 7 个核心字段齐全 |
| `sections` | 是 | 按论文顺序的章节笔记 | 覆盖 `prepare.json` 章节，顺序一致 |
| `knowledge_points` | 是 | 去重知识点 | `term` 非空、`definition` 可独立理解 |
| `limitations` | 是 | 局限与前提 | ≥2 条，至少 1 条含具体条件 |
| `uncertainty` | 是 | 不确定项 | 覆盖所有未核验/抽取异常 |
| `sources` | 是 | 来源文件/页码范围 | 至少含 PDF 文件名 |
| `verification` | 是 | 机器校验统计 | 由 `finalize` 生成，不要手改 |
| `contract_check` | 是 | 合同字段逐项核对 | 由 `finalize` 生成 |
| `change_log` | 是 | 变更记录 | 至少 prepare/finalize 两条 |
| `answers` | 否 | 对 task.md 问题的回答 | 每个问题一条，附证据 |

## 论文卡片 `card`

| 字段 | 写什么 | 反例 |
|---|---|---|
| `research_question` | 一句话问题，含对象与目标 | "研究深度学习"（太泛） |
| `motivation` | 现有方法的具体缺口 | "很重要"（无信息） |
| `data` | 数据集名、规模、语言、划分、预处理 | "用了很多数据" |
| `methods` | 方法名 + 关键机制 3–5 条 | 只写"提出新模型" |
| `conditions` | 成立前提：模型规模、训练预算、任务/语言、假设 | 留空 |
| `findings` | 带数字/方向的发现，逐条 | "效果很好" |
| `contributions` | 作者声称的贡献，与 findings 区分 | 与 findings 重复 |
| `limitations` | 作者承认 + 你推断（标注"推断"） | "未来工作"式空话 |

**NOT_REPORTED**：论文确实没给（如未报告参数量）时写 `"NOT_REPORTED"`，不要用 0 或编造；
同时在 `uncertainty` 里记一条。

## 章节笔记 `sections[]`

```json
{"sid":"S6","title":"Attention","page_start":3,"page_end":5,
 "summary":"本节先定义注意力函数，再给出缩放点积与多头两种实现……",
 "key_points":[{"text":"缩放因子 1/√dk 用于抵消大 dk 时点积过大导致的梯度问题",
                "evidence":[{"sid":"S6","pid":"S6-P2","quote":"We suspect that for large values of dk, the dot products grow large in magnitude, pushing the softmax function into regions where it has extremely small gradients."}]}],
 "status":"complete"}
```

- `summary`：按本节**论证顺序**写（先问题/定义，再方法，再结果/结论），不要按模板。
- `key_points`：每条一个可检验的断言；数字必须与 quote 一致。
- `status`：`complete`（summary+key_points）/ `partial`（只有 summary）/ `missing`。

## 知识点 `knowledge_points[]`

| 字段 | 说明 |
|---|---|
| `term` | 规范术语；缩写给全称，如 `multi-head attention (MHA)` |
| `type` | `concept` / `method` / `metric` / `dataset` / `task` / `finding` |
| `definition` | 一句话，脱离上下文可懂 |
| `aliases` | 同义词/缩写/旧名，用于检索合并 |
| `evidence` | 定义或首次提出处的原文引文 |
| `confidence` | `high`（有 verified 引文）/ `medium` / `low` |

去重规则：先按 `norm(term)` 精确去重；同义（如 "self-attention" 与 "intra-attention"）合并到更常用的一条，
另一个放 `aliases`。`finalize` 会做精确去重并保留首次出现。

## 证据 `evidence[]`

```json
{"sid":"S6","pid":"S6-P2","quote":"原文 ≤200 字符","verified":true,
 "check_type":"machine-verified","page":4}
```

- `quote` 必须是**原文连续子串**（可跨行，管道会做空白/断词归一）；
- `check_type`：`machine-verified`（精确命中）/ `machine-repaired`（裁剪修复）/ `unverified`；
- 不要手写 `page`/`verified`，由 `finalize` 填；手写的会被覆盖。
