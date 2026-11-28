# 示例

- `case.example.json`：最小 `case.json`，含 `case_id` 与 `output_contract.required`。
- `notes_draft.example.json`：模型要写的语义草稿形状；`quote` 必须是原文，`evidence` 可省略 `sid`（由所在节推断）。

完整输入/输出不在这里重复，见仓库根目录 `results/`：

- `results/attention/`：Attention Is All You Need（双栏，20 节，43/43 锚点）
- `results/rag/`：RAG（单栏，21 节，31/31 锚点）

每个目录含 `result.json`（交付主文件）、`notes.md`（人读版）、`verification.json`（校验明细）、
`preview.png`（章节覆盖图，`--preview` 可选产物，不进入提交包）。复制一份到 `examples/` 会超过技能包 2MB 限制，故只给路径说明。
