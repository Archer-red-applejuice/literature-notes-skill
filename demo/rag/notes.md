# Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks
> Patrick Lewis; Ethan Perez; Aleksandra Piktus; Fabio Petroni; Vladimir Karpukhin; Naman Goyal; Heinrich Küttler; Mike Lewis; Wen-tau Yih; Tim Rocktäschel; Sebastian Riedel; Douwe Kiela · 2020 · NeurIPS 2020 · PDF: 19 p.

**状态 / Status**: `complete`  
**机器可核验锚点 / Verified anchors**: 31/31  

## 摘要 / Summary

论文提出 RAG：把预训练生成模型（BART-large，参数化记忆）与可微检索器（DPR，非参数记忆）结合，用输入检索 Wikipedia 段落并作为生成条件，端到端微调。作者给出两种边缘化方式：RAG-Sequence 对整条输出使用同一文档，RAG-Token 允许每个 token 选择不同文档。在四个开放域 QA 任务上取得当时最优，MSMARCO NLG 比 BART 高 2.6 BLEU/2.6 ROUGE-L，FEVER 三分类与 SOTA 差距在 4.3% 内；人工评估中 RAG 比 BART 更 factual（42.7% vs 7.1%）。边界：知识源固定为 2018 年 12 月 Wikipedia（2100 万段），任务均为英文。

## 论文卡片 / Paper card

| 字段 / Field | 内容 / Value |
|---|---|
| research_question | 能否用一个通用的“检索 + 生成”微调配方，在多个知识密集型任务上同时超过纯参数化模型与任务专用检索管线？ |
| motivation | 预训练语言模型把知识存在参数里，难以更新、难以追溯来源、易幻觉；混合参数化与非参数化记忆可缓解，但此前只用于抽取式任务。 |
| data | 知识源为 2018 年 12 月 Wikipedia dump，切成 100 词不重叠段落共 2100 万段；任务数据：NQ、TriviaQA、WebQuestions、CuratedTrec（开放域 QA），MSMARCO NLG v2.1（抽象式 QA），SearchQA 划分的 Jeopardy 问答生成（100K/14K/27K），FEVER（事实验证）。 |
| methods | 检索器 DPR 双编码器（BERT_BASE 文档/查询编码器，冻结文档编码器与索引）；生成器 BART-large（400M 参数）；RAG-Sequence 与 RAG-Token 两种边缘化；FAISS + HNSW 近似 MIPS；训练时 k∈{5,10}，测试 k 由 dev 选。 |
| conditions | 结果成立前提：英文任务；Wikipedia 单一知识源（2018-12 dump）；检索器用 DPR 在 NQ/TriviaQA 上的检索监督初始化；生成器为 BART-large；k 取 5 或 10；训练只微调查询编码器与 BART，文档编码器与索引固定。 |
| findings | 四个开放域 QA 任务全部达到当时 SOTA（TQA 仅在 T5 可比划分上）。; 检索文档不含正确答案时仍能答对 11.8%（NQ），抽取式模型为 0%。; MSMARCO NLG:RAG-Sequence 比 BART 高 2.6 BLEU 与 2.6 ROUGE-L。; FEVER 三分类与 SOTA 差距 4.3% 以内，且不使用检索中间监督。; Jeopardy 人工评估：RAG 更 factual 的比例 42.7%，BART 仅 7.1%。; 学习到的检索优于冻结/BM25 检索（FEVER 上 BM25 最好）。 |
| contributions | 提出 RAG：参数化与非参数化记忆结合的通用微调配方。; 给出 RAG-Sequence / RAG-Token 两种边缘化与对应解码方案（含 Thorough Decoding）。; 在 QA、生成、分类多类任务上验证，并展示索引可热替换而无需重训。 |
| limitations | 知识源固定为单一 Wikipedia dump 与固定文档编码器；更新知识需重建索引，检索延迟与存储成本未系统评估。【推断】; 任务全部为英文，跨语言与多模态未验证。; 生成仍可能 hallucinate；论文只做人工事实性评估，未给出自动溯源指标。; RAG-Sequence 的 Thorough Decoding 需对每个文档额外前向，长输出时成本高。 |

## 章节笔记 / Section notes

### Abstract

`S1` · p.1-1

摘要指出预训练模型把事实知识存于参数，虽在下游任务表现好，但难以访问/精确操作知识、难以追溯来源、难以更新，知识密集任务上落后于专用架构。作者提出 RAG：把参数化记忆与非参数化记忆结合用于生成，并给出通用微调配方。

- **RAG 结合预训练参数化记忆与非参数化（检索）记忆来做语言生成。**
  - ✓ `p.1 · §1 · S1-P1` — “We explore a general-purpose fine-tuning recipe for retrieval-augmented generation (RAG) -- models which combine pre-trained parametric and non-parametric memory for language generation.”

### Introduction

`S2` · p.1-2

引言展开动机：参数化模型无法轻易扩展/修正记忆、难解释预测、会幻觉；混合检索记忆可更新、可检查。REALM 与 ORQA 已把掩码语言模型与可微检索器结合，但局限于抽取式任务。本文把非参数记忆接到预训练生成模型上。

- **纯参数化模型难以扩展/修正记忆、难提供预测依据、可能产生幻觉。**
  - ✓ `p.1 · §2 · S2-P1` — “They cannot easily expand or revise their memory, can’t straightforwardly provide insight into their predictions, and may produce “hallucinations” [38].”

### Methods

`S3` · p.2-3

方法总览：用输入 x 检索文档 z，把 z 作为额外上下文生成 y。模型含检索器 pη(z|x)（返回 top-K 文档分布）与生成器 pθ(yi|x,z,y1:i−1)；通过对潜变量文档边缘化得到输出分布，并据此提出两种模型。

- **RAG 用输入检索 top-K 文档，并把文档作为生成条件。**
  - ✓ `p.2 · §3 · S3-P1` — “We explore RAG models, which use the input sequence x to retrieve text documents z and use them as additional context when generating the target sequence y.”

### Models

`S4` · p.3-3

两种边缘化：RAG-Sequence 对整条输出使用同一检索文档，按 top-K 近似对该文档边缘化；RAG-Token 允许每个目标 token 抽取不同潜文档并分别边缘化，因此答案可组合多篇文档内容。

- **RAG-Sequence 对整条序列使用同一文档；RAG-Token 每个 token 可换文档。**
  - ✓ `p.3 · §4 · S4-P1` — “The RAG-Sequence model uses the same retrieved document to generate the complete sequence.”
  - ✓ `p.3 · §4 · S4-P2` — “In the RAG-Token model we can draw a different latent document for each target token and marginalize accordingly.”

### Retriever: DPR

`S5` · p.3-3

检索器用 DPR：文档与查询各由 BERT_BASE 编码，相关性为稠密向量的点积经 softmax；top-k 检索是 MIPS 问题，可近似次线性求解。本文用 DPR 预训练双编码器初始化并建索引，索引即非参数记忆。

- **检索器为 DPR 双编码器，top-k 文档检索被建模为 MIPS。**
  - ✓ `p.3 · §5 · S5-P1` — “The retrieval component pη(z|x) is based on DPR [26]. DPR follows a bi-encoder architecture:”

### Generator: BART

`S6` · p.3-3

生成器用 BART-large（400M 参数）----预训练 seq2seq Transformer；把输入 x 与检索内容 z 直接拼接作为条件。BART 用去噪目标预训练，在多种生成任务上优于同规模 T5。作者把 BART 参数称为参数化记忆。

- **生成器是 400M 参数的 BART-large，输入与检索文档直接拼接。**
  - ✓ `p.3 · §6 · S6-P1` — “We use BART-large [32], a pre-trained seq2seq transformer [58] with 400M parameters.”

### Training

`S7` · p.3-3

训练联合优化检索器与生成器，仅用输入/输出对，无文档级监督；目标为负边缘对数似然。因更新文档编码器需周期性重建索引、代价高，作者固定文档编码器与索引，只微调查询编码器与 BART。

- **训练不需要“应检索哪篇文档”的监督，只最小化负边缘对数似然。**
  - ✓ `p.3 · §7 · S7-P1` — “We jointly train the retriever and generator components without any direct supervision on what document should be retrieved.”

### Decoding

`S8` · p.4-4

解码：RAG-Token 可把每 token 的边缘概率代入标准 beam search；RAG-Sequence 的序列概率不能分解为逐 token 概率，需对每个文档分别 beam search，再对未出现在某文档 beam 中的假设补前向，称为 Thorough Decoding，长输出时代价大。

- **RAG-Sequence 不能直接用单次 beam search，需逐文档 beam 加额外前向。**
  - ✓ `p.4 · §8 · S8-P2` — “For RAG-Sequence, the likelihood p(y|x) does not break into a conventional per-token likelihood, hence we cannot solve it with a single beam search.”

### Experiments

`S9` · p.4-4

实验设置：所有任务共用 2018 年 12 月 Wikipedia dump，按 100 词切分为 2100 万段；用文档编码器算嵌入、FAISS + HNSW 建单一 MIPS 索引；训练 k∈{5,10}，测试 k 由 dev 选。

- **知识库为 Wikipedia 2018-12，切成 2100 万个 100 词段落。**
  - ✓ `p.4 · §9 · S9-P1` — “Each Wikipedia article is split into disjoint 100-word chunks, to make a total of 21M documents.”

### Open-domain Question Answering

`S10` · p.4-4

开放域 QA 把问题-答案当文本对训练，直接最小化答案负对数似然；与抽取式 QA、闭卷 QA 对比。数据集为 NQ、TriviaQA、WebQuestions、CuratedTrec；CT/WQ 较小，按 DPR 做法用 NQ 模型初始化。

- **开放域 QA 用生成式训练，对比抽取式与闭卷式两类基线。**
  - ✓ `p.4 · §10 · S10-P1` — “We treat questions and answers as input-output text pairs (x, y) and train RAG by directly minimizing the negative log-likelihood of answers.”

### Abstractive Question Answering

`S11` · p.4-5

抽象式 QA 用 MSMARCO NLG v2.1：只给问题与参考答案，不使用提供的十篇 gold passages，当作开放域任务；因此部分问题在无 gold 段落时不可答，且部分问题 Wikipedia 无法覆盖，RAG 可借助参数化知识作答，性能会低于使用 gold 段落的模型。

- **MSMARCO 实验刻意不使用 gold passages，按开放域设置评估。**
  - ✓ `p.4 · §11 · S11-P1` — “We do not use the supplied passages, only the questions and answers, to treat MSMARCO as an open-domain abstractive QA task.”

### Jeopardy Question Generation

`S12` · p.5-5

Jeopardy 问题生成作为非 QA 的生成任务：给定答案实体生成精确的事实性问句，比常规短问题更难。用 SearchQA 划分（100K/14K/27K），与 BART 对比，指标为 SQuAD 调优的 Q-BLEU-1（更重实体匹配）。

- **Jeopardy 生成用 SearchQA 划分，评价指标为 Q-BLEU-1。**
  - ✓ `p.5 · §12 · S12-P2` — “We use the splits from SearchQA [10], with 100K train, 14K dev, and 27K test examples.”

### Fact Verification

`S13` · p.5-5

FEVER 事实验证：判断 claim 被 Wikipedia 支持、反驳或信息不足，需要检索证据并推理。作者把三类标签映射为单个输出 token，直接用 claim-class 对训练，且不使用检索证据监督。

- **FEVER 被转化为单 token 分类，且不使用检索证据监督。**
  - ✓ `p.5 · §13 · S13-P1` — “We map FEVER class labels (supports, refutes, or not enough info) to single output tokens and directly train with claim-class pairs.”

### Results

`S14` · p.5-5

结果章无独立导语，正文直接进入 4.1 开放域 QA，随后 4.2 抽象式 QA、4.3 Jeopardy、4.4 FEVER、4.5 附加结果。


### Open-domain Question Answering

`S15` · p.5-5

开放域 QA：RAG 在四个数据集上均刷新 SOTA（TQA 仅在 T5 可比划分）。它兼具闭卷生成的灵活性与开卷检索的性能，且不需要 REALM/T5+SSM 的显著 span 掩码预训练；也不需要 DPR 的重排器与抽取式 reader。检索文档不含答案时仍能答对 11.8%（NQ），抽取式模型为 0%。

- **RAG 在四个开放域 QA 任务上均达新 SOTA（TQA 限 T5 可比划分）。**
  - ✓ `p.5 · §15 · S15-P1` — “On all four open-domain QA tasks, RAG sets a new state of the art (only on the T5-comparable split for TQA).”
- **答案不在检索文档中时，RAG 仍达 11.8% 正确率，抽取式模型为 0%。**
  - ✓ `p.5 · §15 · S15-P2` — “RAG can generate correct answers even when the correct answer is not in any retrieved document, achieving 11.8% accuracy in such cases for NQ, where an extractive model would score 0%.”

### Abstractive Question Answering

`S16` · p.6-6

抽象式 QA：RAG-Sequence 在 MSMARCO NLG 上比 BART 高 2.6 BLEU 与 2.6 ROUGE-L，接近使用 gold passages 的 SOTA；定性上幻觉更少、事实更准，生成也更多样。

- **MSMARCO 上 RAG-Sequence 比 BART 高 2.6 BLEU 与 2.6 ROUGE-L。**
  - ✓ `p.6 · §16 · S16-P1` — “RAG-Sequence outperforms BART on Open MS-MARCO NLG by 2.6 Bleu points and 2.6 Rouge-L points.”

### Jeopardy Question Generation

`S17` · p.6-6

Jeopardy：RAG-Token 优于 RAG-Sequence，二者均超 BART 的 Q-BLEU-1。452 对人工评估中，仅 7.1% 的案例 BART 更 factual，42.7% 的案例 RAG 更 factual；RAG 也更 specific。作者解释 RAG-Token 能组合多篇文档，因而适合含两条信息的 Jeopardy 问句。

- **人工评估：RAG 更 factual 的比例 42.7%，BART 仅 7.1%。**
  - ✓ `p.6 · §17 · S17-P1` — “Evaluators indicated that BART was more factual than RAG in only 7.1% of cases, while RAG was more factual in 42.7% of cases, and both RAG and BART were factual in a further 17% of cases”

### Fact Verification

`S18` · p.6-7

FEVER：三分类下 RAG 与 SOTA 差距 4.3% 以内；SOTA 是复杂管线、使用检索中间监督，而 RAG 不需要。

- **FEVER 三分类与 SOTA 差距在 4.3% 以内，且不用检索中间监督。**
  - ✓ `p.6 · §18 · S18-P1` — “For 3-way classification, RAG scores are within 4.3% of state-of-the-art models, which are complex pipeline systems with domain-specific architectures and substantial engineering, trained using intermediate retrieval sup”

### Additional Results

`S19` · p.7-8

附加结果：生成多样性上 RAG-Sequence 高于 RAG-Token，二者均显著高于无多样性解码的 BART；检索消融显示学习到的检索在所有任务上优于冻结检索，FEVER 上 BM25 最好（claim 实体密集，词重叠检索合适），其余任务可微检索明显更好，开放域 QA 尤其关键。

- **学习检索优于冻结检索；FEVER 上 BM25 最好。**
  - ✓ `p.7 · §19 · S19-P1` — “As shown in Table 6, learned retrieval improves results for all tasks.”

### Related Work

`S20` · p.8-9

相关工作分两支：单任务检索（QA、fact checking、对话、翻译、语言建模等已有检索增强，但各自为战）；通用 NLP 架构（BART、T5 用单一预训练编码器-解码器，不用检索）。本文的统一之处是用一个检索架构覆盖多任务。

- **本文把以往单任务上的检索增强统一到一个架构，跨多任务验证。**
  - ✓ `p.8 · §20 · S20-P1` — “Our work unifies previous successes in incorporating retrieval into individual tasks, showing that a single retrieval-based architecture is capable of achieving strong performance across several tasks.”

### Discussion

`S21` · p.9-10

讨论总结：RAG 在开放域 QA 达 SOTA，人工评估更 factual、更 specific；检索组件经系统消融验证有效，索引可热替换而无需重训。未来可尝试两组件从零联合预训练。社会影响上，生成更 grounded、更可控可解释，但也需注意知识源偏差。

- **检索索引可热替换以更新知识，无需重新训练模型。**
  - ✓ `p.9 · §21 · S21-P1` — “we illustrated how the retrieval index can be hot-swapped to update the model without requiring any retraining.”

## 知识点 / Knowledge points

| ID | 术语 | 类型 | 说明 | 锚点 |
|---|---|---|---|---|
| K01 | retrieval-augmented generation (RAG) | method | 把检索到的非参数化文档作为生成条件、与预训练生成模型联合微调的框架。 | p.1 · §1 · S1-P1 |
| K02 | RAG-Sequence | method | 整条输出共享同一检索文档，并对 top-K 文档边缘化的 RAG 变体。 | p.3 · §4 · S4-P1 |
| K03 | RAG-Token | method | 每个目标 token 可边缘化不同检索文档的 RAG 变体，便于组合多文档内容。 | p.3 · §4 · S4-P2 |
| K04 | Dense Passage Retrieval (DPR) | method | 用查询/文档双 BERT 编码器做稠密向量检索，按点积排序。 | p.3 · §5 · S5-P1 |
| K05 | non-parametric memory | concept | 模型外部可检索、可替换的文档索引（本文为 Wikipedia 的 MIPS 索引）。 | p.3 · §5 · S5-P1 |
| K06 | Maximum Inner Product Search (MIPS) | method | 在向量集合中找与查询点积最大的 top-k，可用 FAISS/HNSW 近似加速。 | p.3 · §5 · S5-P1 |
| K07 | Thorough Decoding | method | RAG-Sequence 的精确解码：对每个文档分别 beam search，再补前向估计未覆盖假设的概率。 | — |
| K08 | FEVER | task | 基于 Wikipedia 的事实验证数据集，标签为 supports/refutes/not enough info。 | p.5 · §13 · S13-P1 |
| K09 | Q-BLEU-1 | metric | 提高实体匹配权重的 BLEU 变体，与问题生成的人工判断更相关。 | p.5 · §12 · S12-P2 |
| K10 | index hot-swapping | method | 替换文档索引即可更新模型知识，无需重训参数。 | p.9 · §21 · S21-P1 |

## 局限与前提 / Limitations & premises

- 知识源固定为 2018-12 Wikipedia 单一 dump，索引需重建才能更新；检索延迟/存储成本未系统评估。【推断】
- 全部任务为英文，跨语言迁移未验证。
- 生成仍可能幻觉；事实性主要靠人工评估，缺少自动溯源指标。
- RAG-Sequence 的 Thorough Decoding 需要逐文档额外前向，长输出成本高。

## 不确定项 / Uncertainty

- 论文年份/会议按 arXiv 2005.11401 与 NeurIPS 2020 首页信息填写；PDF 元数据不可靠。
- S14 Results 原文无导语（直接进入 4.1），标记 partial 是忠实原文。
- Table 1/2 的逐行分数未全部抄录，仅保留正文明确陈述的数字。

## 来源 / Sources

- rag.pdf (arXiv:2005.11401, 19 pages)

## 变更记录 / Change log

- 初稿：按 prepare 抽取的 21 节逐节撰写，证据引自 digest.md
- prepare: extractor=pymupdf, pages=19, sections=21
- finalize: anchors 31/31 verified, 0 repaired
