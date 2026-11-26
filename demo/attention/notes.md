# Attention Is All You Need
> Ashish Vaswani; Noam Shazeer; Niki Parmar; Jakob Uszkoreit; Llion Jones; Aidan N. Gomez; Łukasz Kaiser; Illia Polosukhin · 2017 · NeurIPS 2017 · PDF: 15 p.

**状态 / Status**: `complete`  
**机器可核验锚点 / Verified anchors**: 43/43  

## 摘要 / Summary

论文提出 Transformer：完全基于注意力、不含循环与卷积的序列转换架构。编码器与解码器各由 6 层堆叠而成，每层用多头自注意力加逐位置前馈网络，并以残差连接和层归一化相连；由于没有循环，模型可高度并行训练。在 WMT 2014 英德任务上取得 28.4 BLEU（比此前最佳集成模型高 2 BLEU 以上），英法任务 41.0 BLEU，训练成本显著低于对比模型。作者还在英语句法分析上验证了迁移能力。结论的边界是：证据主要来自机器翻译与一个句法分析任务，长序列上注意力复杂度随序列长度平方增长。

## 论文卡片 / Paper card

| 字段 / Field | 内容 / Value |
|---|---|
| research_question | 能否去掉循环和卷积，仅用注意力机制构造高质量、可并行的序列转换模型？ |
| motivation | RNN 的时序依赖使训练无法在样本内并行，长序列受内存与批大小限制；卷积模型虽可并行，但关联任意两位置的运算数随距离增长。 |
| data | WMT 2014 英德（约 450 万句对，共享 BPE 词表约 37000 tokens）与英法（3600 万句，32000 word-piece 词表）；句法分析用 Penn Treebank 的 WSJ 部分（约 4 万句）及约 1700 万句半监督语料。 |
| methods | 编码器-解码器各 6 层；缩放点积注意力与多头注意力（8 头）；逐位置前馈网络（dff=2048）；正弦位置编码；残差连接 + 层归一化；Adam + warmup 学习率；dropout 与 label smoothing。 |
| conditions | 结果成立前提：base 模型 dmodel=512、8 个 P100、约 12 小时/10 万步；big 模型 30 万步、3.5 天；评价为 newstest2014 BLEU；语言对为英德/英法；句法分析为 WSJ 及半监督设置。 |
| findings | 英德：big 模型 28.4 BLEU，超过此前最佳（含集成）2.0 BLEU 以上，训练成本更低。; 英法：41.0 BLEU，超过此前所有单模型，训练成本不到此前 SOTA 的 1/4。; 消融：单头注意力比最佳设置低 0.9 BLEU；减小注意力 key 维度 dk 会损害质量。; 句法分析：4 层、dmodel=1024 的 Transformer 在 WSJ 上超过此前所有模型，仅低于 RNNG。 |
| contributions | 提出首个完全基于注意力的序列转换架构 Transformer。; 给出多头注意力、正弦位置编码与训练配方，并公开 Tensor2Tensor 代码。; 在 WMT 英德/英法上刷新 SOTA，同时显著降低训练成本。 |
| limitations | 自注意力每层复杂度 O(n²·d)，序列很长时计算与显存开销随长度平方增长（作者在 4 节以 Table 1 讨论，并列为未来工作）。; 实验集中在机器翻译与英语句法分析，其他模态/任务（图像、音频、视频）未验证。; 结论依赖较大训练预算与数据规模；base/big 的具体配置和 8×P100 环境是复现前提。; 位置编码为固定正弦函数，未系统比较可学习编码在长序列上的表现。 |

## 章节笔记 / Section notes

### Abstract

`S1` · p.1-1

摘要先指出现有序列转换模型依赖复杂 RNN/CNN 与注意力连接，随后提出仅用注意力的 Transformer。作者报告其在两个翻译任务上质量更优、更可并行、训练时间更少，并给出 28.4 BLEU 的关键数字。

- **Transformer 完全摒弃循环与卷积，只依赖注意力机制。**
  - ✓ `p.1 · §1 · S1-P1` — “We propose a new simple network architecture, the Transformer, based solely on attention mechanisms, dispensing with recurrence and convolutions entirely.”
- **英德任务达到 28.4 BLEU，比此前最佳（含集成）高 2 BLEU 以上。**
  - ✓ `p.1 · §1 · S1-P1` — “Our model achieves 28.4 BLEU on the WMT 2014 English-to-German translation task, improving over the existing best results, including ensembles, by over 2 BLEU.”

### Introduction

`S2` · p.2-2

引言先回顾 RNN/LSTM 在序列建模中的统治地位与改进努力，指出其根本限制是逐步计算：隐状态依赖前一步，样本内无法并行，长序列时内存又限制批大小。这构成提出无循环架构的动机。

- **循环结构的时序依赖阻碍样本内并行，序列越长越严重。**
  - ✓ `p.2 · §2 · S2-P2` — “This inherently sequential nature precludes parallelization within training examples, which becomes critical at longer sequence lengths, as memory constraints limit batching across examples.”

### Background

`S3` · p.2-2

背景部分梳理以卷积减少时序计算的工作（Extended Neural GPU、ByteNet、ConvS2S），它们让任意两位置关联的运算数随距离线性或对数增长；Transformer 将其降为常数，代价是注意力加权平均降低有效分辨率，作者用多头注意力补偿。随后给出自注意力（intra-attention）的定义。

- **自注意力是让同一序列不同位置相互关联、从而得到序列表示的机制。**
  - ✓ `p.2 · §3 · S3-P2` — “Self-attention, sometimes called intra-attention is an attention mechanism relating different positions of a single sequence in order to compute a representation of the sequence.”

### Model Architecture

`S4` · p.2-2

模型架构一节先定义编码器-解码器框架：编码器把符号序列映射为连续表示 z，解码器据此逐元素生成输出，且是自回归的----每步把已生成符号作为额外输入。Transformer 在此框架内用堆叠的自注意力与逐位置全连接层实现编码器和解码器。

- **解码器逐符号自回归生成，已生成符号会作为下一步输入。**
  - ✓ `p.2 · §4 · S4-P1` — “At each step the model is auto-regressive [10], consuming the previously generated symbols as additional input when generating the next.”

### Encoder and Decoder Stacks

`S5` · p.3-3

编码器由 6 个相同层堆叠，每层含多头自注意力与逐位置前馈两个子层，子层外有残差连接和层归一化，所有子层与嵌入输出维度均为 512。解码器同样 6 层，额外插入对编码器输出的多头注意力子层，并用掩码阻止位置看到后续位置。

- **编码器与解码器均为 N=6 层堆叠，子层输出维度 dmodel=512。**
  - ✓ `p.3 · §5 · S5-P1` — “The encoder is composed of a stack of N = 6 identical layers.”
- **解码器自注意力被改造为掩码形式，防止看到未来位置。**
  - ✓ `p.3 · §5 · S5-P2` — “We also modify the self-attention sub-layer in the decoder stack to prevent positions from attending to subsequent positions.”

### Attention

`S6` · p.3-5

本节把注意力定义为“查询 + 键值对 → 输出”的映射，输出是值的加权和，权重由查询与键的相容性函数给出。缩放点积注意力用点积计算相容性、除以 √dk 后 softmax；作者解释缩放是为了避免大 dk 时点积过大、softmax 进入梯度极小区域。多头注意力则并行多组注意力再拼接。

- **注意力是对值的加权求和，权重来自查询与键的相容性。**
  - ✓ `p.3 · §6 · S6-P1` — “An attention function can be described as mapping a query and a set of key-value pairs to an output, where the query, keys, values, and output are all vectors.”
- **缩放点积注意力：查询与所有键点积、除以 √dk、softmax 得到权重。**
  - ✓ `p.3 · §6 · S6-P1` — “We compute the dot products of the query with all keys, divide each by √dk, and apply a softmax function to obtain the weights on the values.”

### Position-wise Feed-Forward Networks

`S7` · p.5-5

除注意力子层外，每层还有逐位置前馈网络：对每个位置独立且相同地施加两层线性变换，中间用 ReLU。不同层参数不同；等价于两个 kernel size 为 1 的卷积。输入输出维度 512，内层 2048。

- **前馈网络对每个位置独立施加两层线性变换，中间为 ReLU。**
  - ✓ `p.5 · §7 · S7-P1` — “This consists of two linear transformations with a ReLU activation in between.”
- **内层维度 dff=2048，输入输出维度 dmodel=512。**
  - ✓ `p.5 · §7 · S7-P1` — “The dimensionality of input and output is dmodel = 512, and the inner-layer has dimensionality dff = 2048.”

### Embeddings and Softmax

`S8` · p.5-5

嵌入与 softmax 部分说明：输入/输出 token 用可学习嵌入映射到 dmodel 维；解码器输出经线性变换与 softmax 预测下一词。模型在两个嵌入层与 pre-softmax 线性层间共享同一权重矩阵，并对嵌入权重乘以 √dmodel。

- **两个嵌入层与输出前线性层共享权重矩阵。**
  - ✓ `p.5 · §8 · S8-P1` — “In our model, we share the same weight matrix between the two embedding layers and the pre-softmax linear transformation”

### Positional Encoding

`S9` · p.6-6

由于模型无循环也无卷积，必须显式注入位置信息：在编码器/解码器底部把位置编码加到输入嵌入上，二者维度相同可相加。本文用不同频率的正弦与余弦函数，理由是任意固定偏移 k 下 PE(pos+k) 可表示为 PE(pos) 的线性函数，便于模型学习相对位置。

- **位置编码加到输入嵌入上，用于注入相对或绝对位置信息。**
  - ✓ `p.6 · §9 · S9-P1` — “we add "positional encodings" to the input embeddings at the bottoms of the encoder and decoder stacks.”
- **选用正弦/余弦不同频率，以便模型按相对位置注意。**
  - ✓ `p.6 · §9 · S9-P2` — “We chose this function because we hypothesized it would allow the model to easily learn to attend by relative positions, since for any fixed offset k, PEpos+k can be represented as a linear function of PEpos.”

### Why Self-Attention

`S10` · p.6-7

作者用三个维度比较自注意力与循环/卷积层：每层计算复杂度、可并行度（最少顺序操作数）、长程依赖的路径长度。核心论点是路径越短越易学长程依赖，自注意力把任意两位置的路径降为常数；同时讨论长序列下自注意力的复杂度代价与受限注意力的折中。

- **比较自注意力与循环/卷积的三个维度：复杂度、并行度、路径长度。**
  - ✓ `p.6 · §10 · S10-P1` — “One is the total computational complexity per layer. Another is the amount of computation that can be parallelized, as measured by the minimum number of sequential operations required.”
- **输入输出任意位置间路径越短，长程依赖越易学习。**
  - ✓ `p.6 · §10 · S10-P2` — “The shorter these paths between any combination of positions in the input and output sequences, the easier it is to learn long-range dependencies [12].”

### Training

`S11` · p.7-7

训练章为导语，说明随后 5.1-5.4 分别交代训练数据与批处理、硬件与时间表、优化器、正则化。本节本身不含实验结论。

- **训练配方分为数据/批处理、硬件与调度、优化器、正则化四部分。**
  - ✓ `p.7 · §11 · S11-P1` — “This section describes the training regime for our models.”

### Training Data and Batching

`S12` · p.7-7

训练数据：英德用 WMT 2014，约 450 万句对，共享 BPE 词表约 37000 tokens；英法用更大规模 WMT 2014，3600 万句，32000 word-piece 词表。句对按近似长度分批，每批约 25000 源 tokens 与 25000 目标 tokens。

- **英德约 450 万句对，BPE 共享词表约 37000 tokens。**
  - ✓ `p.7 · §12 · S12-P1` — “We trained on the standard WMT 2014 English-German dataset consisting of about 4.5 million sentence pairs.”
- **英法用 3600 万句、32000 word-piece 词表。**
  - ✓ `p.7 · §12 · S12-P1` — “For English-French, we used the significantly larger WMT 2014 English-French dataset consisting of 36M sentences and split tokens into a 32000 word-piece vocabulary [38].”

### Hardware and Schedule

`S13` · p.7-7

硬件与时间表：单机 8 张 NVIDIA P100。base 模型每步约 0.4 秒，共 10 万步（约 12 小时）；big 模型每步 1.0 秒，共 30 万步（约 3.5 天）。

- **训练使用 8 张 P100；base 模型 10 万步约 12 小时。**
  - ✓ `p.7 · §13 · S13-P1` — “We trained our models on one machine with 8 NVIDIA P100 GPUs.”
  - ✓ `p.7 · §13 · S13-P1` — “We trained the base models for a total of 100,000 steps or 12 hours.”
- **big 模型每步 1.0 秒、30 万步、约 3.5 天。**
  - ✓ `p.7 · §13 · S13-P1` — “The big models were trained for 300,000 steps (3.5 days).”

### Optimizer

`S14` · p.7-7

优化器用 Adam（β1=0.9，β2=0.98，ε=1e-9），学习率按 step 数先线性 warmup 再按 step 的平方根倒数衰减；warmup_steps=4000。

- **Adam 超参 β1=0.9、β2=0.98、ε=1e-9。**
  - ✓ `p.7 · §14 · S14-P1` — “We used the Adam optimizer [20] with β1 = 0.9, β2 = 0.98 and ε = 10−9.”
- **学习率先线性 warmup 4000 步，随后按 step^-0.5 衰减。**
  - ✓ `p.7 · §14 · S14-P1` — “We used warmup_steps = 4000.”

### Regularization

`S15` · p.7-7

正则化有三类：对每个子层输出（加残差前）与嵌入+位置编码之和施加 dropout，base 模型 Pdrop=0.1；以及 label smoothing εls=0.1。作者指出 label smoothing 会损害 perplexity，但提升准确率与 BLEU。

- **base 模型 dropout 率 0.1，作用于子层输出与嵌入和。**
  - ✓ `p.7 · §15 · S15-P1` — “For the base model, we use a rate of Pdrop = 0.1.”
- **label smoothing 取 0.1,损害 perplexity 但提升 BLEU。**
  - ✓ `p.7 · §15 · S15-P1` — “During training, we employed label smoothing of value εls = 0.1 [36]. This hurts perplexity, as the model learns to be more unsure, but improves accuracy and BLEU score.”

### Results

`S16` · p.8-8

结果章没有独立导语，正文直接从 6.1 机器翻译开始，随后是 6.2 模型变体与 6.3 英语句法分析。因此本节只作章节定位，具体结论见后续三节。


### Machine Translation

`S17` · p.8-8

机器翻译结果：big 模型在英德 newstest2014 上 28.4 BLEU，超过此前最佳（含集成）2.0 BLEU 以上，训练 3.5 天/8 P100；英法 41.0 BLEU，超过所有已发表单模型且训练成本不足此前 SOTA 的 1/4。base 模型也已超过此前所有已发表模型与集成，成本仅为其一小部分。base 用最后 5 个 checkpoint 平均，big 用最后 20 个。

- **英德 big 模型 28.4 BLEU，领先此前最佳 2.0 BLEU 以上。**
  - ✓ `p.8 · §17 · S17-P1` — “the big transformer model (Transformer (big) in Table 2) outperforms the best previously reported models (including ensembles) by more than 2.0 BLEU, establishing a new state-of-the-art BLEU score of 28.4.”
- **英法 41.0 BLEU，训练成本不到此前 SOTA 的 1/4。**
  - ✓ `p.8 · §17 · S17-P1` — “our big model achieves a BLEU score of 41.0, outperforming all of the previously published single models, at less than 1/4 the training cost of the previous state-of-the-art model.”

### Model Variations

`S18` · p.8-9

模型变体在英德 newstest2013 开发集上做消融（beam search、无 checkpoint 平均），结果在 Table 3。主要发现：减小注意力 key 维度 dk 会损害质量；在计算量固定时改变头数与 key/value 维度，单头比最佳设置低 0.9 BLEU，头数过多同样下降。

- **减小 key 维度 dk 会降低模型质量。**
  - ✓ `p.9 · §18 · S18-P2` — “In Table 3 rows (B), we observe that reducing the attention key size dk hurts model quality.”
- **单头注意力比最佳设置低 0.9 BLEU，头数过多也会下降。**
  - ✓ `p.9 · §18 · S18-P2` — “While single-head attention is 0.9 BLEU worse than the best setting, quality also drops off with too many heads.”

### English Constituency Parsing

`S19` · p.9-10

为检验泛化，作者在英语成分句法分析上训练 4 层、dmodel=1024 的 Transformer：WSJ 约 4 万句，词表 16K；半监督设置加入约 1700 万句高置信语料，词表 32K。结果显示无任务特定调优也优于此前所有模型，仅低于 Recurrent Neural Network Grammar。

- **句法分析用 4 层、dmodel=1024，WSJ 约 4 万训练句。**
  - ✓ `p.9 · §19 · S19-P1` — “We trained a 4-layer transformer with dmodel = 1024 on the Wall Street Journal (WSJ) portion of the Penn Treebank [25], about 40K training sentences.”
- **结果优于此前所有模型，仅低于 RNNG。**
  - ✓ `p.9 · §19 · S19-P2` — “yielding better results than all previously reported models with the exception of the Recurrent Neural Network Grammar [8].”

### Conclusion

`S20` · p.10-10

结论回顾：Transformer 是首个完全基于注意力的序列转换模型，用多头自注意力替代编码器-解码器中的循环层；在英德/英法均达新 SOTA，英德最佳模型甚至超过此前所有集成；训练显著快于循环/卷积架构。作者公开 Tensor2Tensor 代码，并提出向其他模态、受限注意力、降低生成序列化程度的未来方向。

- **Transformer 是首个完全基于注意力、替代循环层的序列转换模型。**
  - ✓ `p.10 · §20 · S20-P1` — “we presented the Transformer, the first sequence transduction model based entirely on attention, replacing the recurrent layers most commonly used in encoder-decoder architectures with multi-headed self-attention.”

## 知识点 / Knowledge points

| ID | 术语 | 类型 | 说明 | 锚点 |
|---|---|---|---|---|
| K01 | Transformer | concept | 完全基于注意力、无循环无卷积的编码器-解码器序列转换架构。 | p.1 · §1 · S1-P1 |
| K02 | self-attention (intra-attention) | method | 让同一序列内不同位置相互关联以计算序列表示的注意力机制。 | p.2 · §3 · S3-P2 |
| K03 | scaled dot-product attention | method | 用查询与键的点积除以 √dk 后 softmax 得到权重，对值加权求和。 | p.3 · §6 · S6-P1 |
| K04 | multi-head attention | method | 并行执行多组注意力、各自投影后再拼接的注意力形式，本文用 8 头。 | — |
| K05 | positional encoding | concept | 加到输入嵌入上的位置信号，使无循环模型能利用 token 顺序。 | p.6 · §9 · S9-P1 |
| K06 | residual connection + layer normalization | method | 每个子层输出为 LayerNorm(x + Sublayer(x))，用于稳定深层训练。 | p.3 · §5 · S5-P1 |
| K07 | label smoothing | method | 训练时把硬标签平滑为软分布（本文 ε=0.1），提升 BLEU 但损害 perplexity。 | p.7 · §15 · S15-P1 |
| K08 | BLEU | metric | 机器翻译常用的 n-gram 精确率指标，本文主结果为 newstest2014 BLEU。 | p.8 · §17 · S17-P1 |
| K09 | byte-pair encoding (BPE) | method | 把词切分为子词单元的编码方式，本文英德共享词表约 37000 tokens。 | p.7 · §12 · S12-P1 |
| K10 | warmup learning rate schedule | method | 前 4000 步线性升高学习率，之后按 step^-0.5 衰减。 | p.7 · §14 · S14-P1 |
| K11 | checkpoint averaging | method | 对训练末期的多个 checkpoint 取平均作为最终模型（base 用 5 个，big 用 20 个）。 | p.8 · §17 · S17-P2 |

## 局限与前提 / Limitations & premises

- 自注意力每层复杂度随序列长度平方增长，长输入（图像/音频/视频）需要受限注意力等改造，本文未实现。
- 实验仅覆盖机器翻译（英德、英法）与英语句法分析，跨语言、跨模态的泛化未验证。【推断】
- 结果依赖 8×P100 与 12 小时~3.5 天训练预算；小算力复现结论可能不同。【推断】
- 位置编码固定为正弦函数，未与可学习编码做系统对比。

## 不确定项 / Uncertainty

- 论文年份/会议取自 arXiv 元数据与首页注记（NeurIPS 2017），PDF 抽取的 created 字段不可靠，故以 draft.paper 显式给出。
- S16 Results 在原文中无导语（正文直接进入 6.1），该节标记为 partial 是忠实于原文，而非遗漏。
- Table 2/3/4 的逐行数值未全部写入笔记，仅保留正文明确陈述的关键数字；完整表格需查原文。

## 来源 / Sources

- attention.pdf (arXiv:1706.03762, 15 pages)

## 变更记录 / Change log

- 初稿：按 prepare 抽取的 20 节逐节撰写，证据引自 digest.md
- prepare: extractor=pymupdf, pages=15, sections=20
- finalize: anchors 43/43 verified, 0 repaired
