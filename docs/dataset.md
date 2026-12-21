# GraphBridge 数据说明 v0.2.0

## 可以检验什么

Geo 是根据孟加拉国真实行政隶属关系生成的受控任务。它检验给定实体别名时能否跨语言找齐两条证据、识别冲突并在链条断裂时拒答。题目和短句来自模板。地名的译名、拼写和层级沿用源数据，未逐条进行母语审校。它不能单独证明开放域孟加拉语问答能力。

XQuAD 英文原题提供独立阅读理解对照。两套任务分开计分。未把 TyDi QA、HotpotQA、MKQA 或 2Wiki 的分数或题目混入本版。后续若要验证自然孟加拉语提问，优先加入带原文标注的 TyDi QA GoldP 孟加拉语子集。

## 来源与许可

- [Bangladesh GeoCode](https://github.com/nuhil/bangladesh-geocode/tree/c4b950b5cd2a65d42d75b12f7fad459e12777df6)，Nuhil Mehdy 与贡献者。仓库 MIT 声明保留在 data/LICENSE.geo。上游还包括 Bangladesh Bureau of Statistics、UN OCHA 发布的 [COD-AB](https://data.humdata.org/dataset/cod-ab-bgd)，按 [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/) 署名。这里选取地名及隶属关系，做规范化、筛选、模板生成与模拟干预。干扰事实只用于评测，不能作为地理资料引用。
- [XQuAD](https://github.com/google-deepmind/xquad/tree/7d30520c717524000f0d9d2f9c10a069acd9d285)，Artetxe、Ruder、Yogatama 等，源于 SQuAD。英文文件按 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 使用。只做 JSONL 转换及段落关联，派生内容沿用该许可。保留原始题号，1190 条记录有 1187 种题面。重复项见 results/data_statistics/xquad_duplicates.csv。复现原版使用全部题号，去重分析应另报。
- 固定提交、下载地址与文件摘要见 [sources.json](../data/sources.json)。不向仓库提交下载原件或完整派生语料。

## 从源表到题目

读取 4540 条 Union、495 条 Upazila 和 64 条 District。统一 NFC 与空格，在同层删除任一语言重名、空名或无编码记录，核验父键及 BBS 前缀。保留 3214 条 Union 到 Upazila 的边、469 条 Upazila 到 District 的边。首跳文档和次跳文档分开，每个事实只保留一种语言。生成的题面指向唯一 Union。双语别名表不含父级或答案关系。

固定 Python 3.12 和种子 57。按 District 整组分配，训练、开发、测试各覆盖 18、9、37 个 District。每个多跳问题使用不同的桥接 Upazila。三组共享检索语料，标注路径、问题实体和上级行政单元跨组隔离。模板跨组复用，测量的是新实体上的泛化。试运行 20 题属于训练集，不额外计分。

| 子任务 | 问题 → 证据 | 训练 | 开发 | 测试 |
| --- | --- | ---: | ---: | ---: |
| bn_single | 孟 → 孟，问所属 Upazila | 40 | 20 | 80 |
| cross_single | 孟 → 英，问所属 Upazila | 40 | 20 | 80 |
| en_multi | 英 → 英，问所属 District | 40 | 20 | 80 |
| cross_multi | 孟 → 英，问所属 District | 40 | 20 | 80 |
| robust | 孟 → 英，两跳干预 | 40 | 20 | 80 |

标准答案为证据中的地名原文，无行政层级后缀。跨语言组预期英文地名。比较系统时应统一可用别名资源，并单列禁用别名的结果。单语组和跨语言组使用不同实体，不应把组间差距直接解释成语言导致的因果效应。

## 评测时如何使用

```python
from src.retrieval.dataset import DATA, public_input, read

corpus = read(DATA / "corpus/geo.jsonl")
for gold in read(DATA / "processed/dev.jsonl"):
    query, visible_docs = public_input(gold, corpus)
    # 只向检索器提供 query 和 visible_docs。gold 仅供评分。
```

每道干预题必须在检索和建图前应用增删，不能复用未过滤的邻接表。按文档 ID 排序以免注入位置泄漏标签。切换问题时恢复原库。不要给模型提供原始地名表、题型、路径、可答性或增删记录。

- normal 使用完整链。similar 注入一个名字接近的虚构实体，仍应作答。
- missing 隐藏第二跳。broken 隐藏第一跳。conflict 为相同实体注入另一条同等可信的矛盾隶属关系。三类均应拒答，各有 20 道测试题。
- reference_chain 记录干预前的路径，hop_count 表示原始推理深度。不可答题的 answers 和 evidence_ids 为空。题目来自不同实体，若研究干预前后变化，需额外对同题恢复原库做配对比较。
- 测试集有 340 道可答题和 60 道拒答题。分别报告可答题 EM、完整链召回率、缺证和冲突拒答率、覆盖率及条件幻觉率。仅在开发集调整阈值。

## 复现和检查

运行 `./scripts/data.sh` 先下载或核验 4 份缓存，再运行试点、全量处理、校验和测试。统计见 [分布表](../results/data_statistics/splits.csv)、[汇总](../results/data_statistics/summary.json) 和 [图表](../results/data_statistics/distribution.svg)。自动检查包括原文答案偏移、重复、漏边、父级编码、干预、标签和跨集合泄漏。程序检查不能替代语言审校。
