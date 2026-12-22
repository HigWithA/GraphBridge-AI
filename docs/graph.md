# M3 地理知识图谱与路径搜索

## 复现

在完成数据准备的项目根目录运行。前三行无需启动 Ollama。

```sh
.venv/bin/python -m scripts.chat 'Which district does Baramchal Union belong to?' --mode M3 --retrieve-only
.venv/bin/python -m experiments.run_graph --split dev
.venv/bin/python -m experiments.run_baselines --split dev --retrieve-only --include-graph
.venv/bin/python -m scripts.chat 'Which district does Baramchal Union belong to?' --mode M3
```

终端支持 --algorithm bfs、dijkstra、astar，--budget 限制出队次数，默认 32。POST /api/retrieve、/api/chat 和 /api/chat/stream 支持以下输入。返回的 graph 包含起点候选文档、路径、原始证据 ID、搜索轨迹、代价、耗时和终止原因。若 k 不足以容纳全部证据，返回 insufficient_k，避免仅展示部分冲突。

```json
{"question":"Which district does Baramchal Union belong to?", "mode":"M3", "algorithm":"astar", "budget":32, "k":5}
```

## 图谱边界

只解析 Geo 的三种行政隶属句式，起点为 Union，终点为 Upazila 或 District。根据类型和原文名称区分节点，双语别名仅用于起点匹配。3683 条证据形成 3872 个节点，含 3214 个 Union、594 个 Upazila 名称节点、64 个 District。不同文字形式可能指同一行政单位，不能将节点数解释成真实行政单位数量。当前不支持任意段落抽取、通用自然语言问答或 XQuAD 建图。

每题先对可见文档增删，再执行 M2 检索和建图。图中保留每条边的原始证据 ID。基础图仅用于未干预语料。缺失边不会由原表补全。首跳或同一末跳主体存在多个不同上级时标记 conflict。未找到、超预算、缺证和冲突时直接返回 UNKNOWN，不调用模型。规则处理仅限此层次结构，不检查生成后的引用。

## 搜索过程

从 M2 前五条记录中选出 Union 起点，零起算排名除以候选总数作为初始成本。问题模板确定目标层级。以地名和别名的词集合 Jaccard 相似度最大值 s 表示起点匹配度。每条边成本为 1 + 0.5(1 − s)。只有起点与问题中的完整实体名或对应别名一致，且到达目标类型才接受路径。

BFS 按深度出队，Dijkstra 按累计成本 g 出队，A* 按 g+h 出队。类型启发对照令 h 为剩余层数，完整启发将剩余层数乘以本路径边成本。该估计依赖每跳恰好上升一级的结构和固定起点，不含神经语义模型。启发项对完整路径精确反映剩余步数成本，无法判断后续是否断链。不同起点到达同一节点时保留各自路径。首次接受目标后检查同主体的其他末跳边。

## 开发集结果

[汇总](../results/graph/dev.json) 固定 100 道开发题。Recall@5 按 85 道可答题计算，完整链按其中 45 道两跳题计算。平均展开数按全部 100 题计算，只统计取出非目标节点后检查出边的次数。出队上限 32 包括终点。实际搜索计时不含建图、候选检索和模型生成，逐题路径与计时保存在 results/runs/graph-*。

| 方法 | Recall@5 | 完整链 | 平均展开数 |
| --- | ---: | ---: | ---: |
| M2 | 74.71% | 2/45 | — |
| 精确地名索引后直接沿边查找 | 100% | 45/45 | — |
| BFS | 100% | 45/45 | 4.83 |
| Dijkstra | 100% | 45/45 | 4.52 |
| 仅类型启发 A* | 100% | 45/45 | 2.10 |
| 类型与地名匹配启发 A* | 100% | 45/45 | 2.02 |

A* 返回 85 条完整路径，10 题无路径，5 题检测到冲突。直接查找也达到满召回，说明本数据上主要收益来自结构化关联。相对仅类型启发，增加地名匹配后平均少展开 0.08 个节点。不能据此声称通用准确率或端到端速度提升。将上限降到 3 次出队时，BFS 和 Dijkstra 各找齐 20/45，两个 A* 都是 45/45。该预算特意设在两跳路径可完成的最低出队数，用于压力测试。

## 生成检查

训练试点的四类正常样例分别抽取第一题，直接加载本机 Gemma 4 E4B 权重，使用此前的 CPU 适配器和 8 token 上限。Baramchal 与 Badolpur 两道多跳题均返回正确地区名及 District 后缀，只引用了第二条记录。路径完整与引用完整须分别衡量。没有运行全量生成或正式测试。后续引用校验需保留原始 EM，并另报规范化匹配。
