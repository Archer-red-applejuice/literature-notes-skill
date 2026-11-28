# 提交前检查单 / Quality checklist

逐项判定，全部通过再交付。每项都给了**可执行判据**，不靠感觉。

| # | 检查项 | 通过判据 | 怎么查 |
|---|---|---|---|
| 1 | 章节对齐 | `result.sections[].sid` 集合与顺序 = `prepare.json.sections` | `python -c` 对比两列表 |
| 2 | 章节完整 | 每个 sid 都有 `summary`；无 `missing` | `verification.sections_complete == sections_total` |
| 3 | 摘要质量 | 3–6 句，含问题/方法/数据/结果/边界 | 人工读；不出现"本文提出了一种方法"单句 |
| 4 | 卡片齐全 | 7 个核心字段非空 | `card` 键检查 |
| 5 | 条件与前提 | `card.conditions` 含任务/语言/规模/预算至少两项 | 人工读 |
| 6 | 数字一致 | 正文数字都能在对应 quote 找到 | 抽查 3 个数字，grep quote |
| 7 | 锚点核验率 | `verification.anchor_rate ≥ 0.95` | `verify` 输出 |
| 8 | 未核验项透明 | 每条 unverified 都有 `reason` + `uncertainty` 记录 | `verification.json.unverified` |
| 9 | 知识点去重 | 无重复 term；同义合并到 aliases | 看 `knowledge_points[].term` |
| 10 | 局限有前提 | ≥2 条，至少 1 条含具体数据集/规模/语言 | 人工读 |
| 11 | 合同覆盖 | `contract_check` 无 `present:false` | `verify` 输出 `contract_missing` |
| 12 | 文件完整 | `result.json`/`notes.md`/`verification.json` 存在、JSON 可解析，且输出目录无二进制文件 | `ls` + `json.load` |

## 快速自检命令

```bash
python3 "$SKILL_DIR/scripts/pipeline.py" verify --result /app/output/result.json
python3 - <<'PY'
import json
r=json.load(open('/app/output/result.json',encoding='utf-8'))
p=json.load(open('/app/work/prepare.json',encoding='utf-8'))
assert [s['sid'] for s in r['sections']]==[s['sid'] for s in p['sections']], "章节顺序不一致"
assert r['verification']['anchor_rate']>=0.95, r['verification']
assert not [c for c in r['contract_check'] if not c['present']]
print("OK", r['status'], r['verification'])
PY
```

## 不合格时优先修什么

1. **合同字段缺失**（直接判不完整）→ 补字段，重跑 finalize；
2. **章节缺失/乱序**（"对不上"）→ 检查 `prepare.json` 章节，必要时换抽取器；
3. **锚点率 < 0.95**（"找不回"）→ 替换未核验引文；
4. **摘要/卡片空洞**（"留不住"）→ 补条件、数据、发现的具体内容；
5. 其余（措辞、排版）最后处理。
