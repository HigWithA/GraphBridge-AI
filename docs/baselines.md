# v0.3.0 检索与问答

## 运行

项目根目录运行 `./scripts/data.sh` 生成数据。本地缓存齐全时可加 `--offline`。以下命令各自独立。

```sh
.venv/bin/python -m scripts.build_index
.venv/bin/python -m scripts.chat --mode M2
.venv/bin/python -m scripts.chat --corpus xquad 'How many points did the Panthers defense surrender?' --retrieve-only
.venv/bin/python -m experiments.run_baselines --retrieve-only --split dev
.venv/bin/python -m experiments.run_baselines --retrieve-only --split dev --no-aliases
.venv/bin/python -m experiments.run_baselines --split pilot --limit 2
```

交互模式输入 /quit 退出。生成需要启动本机 Ollama，默认 gemma4:e4b。用 GRAPHBRIDGE_MODEL、GRAPHBRIDGE_OLLAMA_URL 更改模型和地址。温度 0，随机种子 57，最多生成 96 个 token。请求超时默认 180 秒，收到首个文本片段后不再重试。空响应与中断视作错误。接入其他模型时需确认支持 think=false。

运行 `run.py` 后打开 http://127.0.0.1:8000/docs。GET /api/models 查询已安装模型。POST /api/retrieve、/api/chat、/api/chat/stream 共用请求体，流式接口每行返回一个 JSON，依序为 retrieval、token、result，失败时为 error。

```json
{"question":"কুশখালী ইউনিয়নটি কোন উপজেলায় অবস্থিত?", "mode":"M2", "corpus":"geo", "k":5, "encoder":"concept", "aliases":true}
```

## 检索约定

- M0 闭卷，不加载知识库。M1 将包含孟加拉文的问题限于孟加拉文文档，其余使用英文。BM25 参数 k1=1.5、b=0.75。
- M2 在两种语言的文档中检索。最长匹配扩展 Union 别名。词法分支为 BM25。默认向量分支使用领域概念映射、词频和逆文档频率加权、L2 归一化、余弦相似度。两个分支各取前 50，通过 RRF 融合，常数 60，同分按文档 ID 排序。该向量没有经过神经网络训练。
- 备选 E5 仅替换向量分支，原问题使用 query 前缀，证据用 passage 前缀。需要联网安装和取得权重。执行 `uv pip install -r requirements-e5.txt` 后运行 `.venv/bin/python -m scripts.build_index --encoder e5`。后续命令也需显式加 `--encoder e5`。E5 文档向量缓存在 data/indices，换权重需重建缓存。默认稀疏索引按进程构建，进程退出后释放。
- 干预题先生成独立可见语料，再计算词频、向量和排名。原始问答标签、隐藏文档和干预类型不进入提示词。返回的 citations 是从模型的 [数字] 标记映射出的文档 ID，不保证引用正确。

## 指标与结果

每次实验在 results/runs 下生成配置、逐题预测和汇总。只接受 pilot 和 dev。pilot 是训练集 20 题，dev 共 100 题。检索模式跳过 M0 和生成，生成模式会对同一问题执行三个模式。脚本在模型离线时停止，保留已完成的逐题记录。

| 开发集检索 | Recall@1 | Recall@5 | 完整链@5 |
| --- | ---: | ---: | ---: |
| M1 | 35.29% | 35.29% | 0/45 |
| M2 关闭别名 | 35.29% | 35.29% | 0/45 |
| M2 默认 | 64.12% | 74.71% | 2/45 |

Recall 是 85 道可答题各自命中金标证据比例的平均值。完整链命中要求前五条覆盖全部金标，仅统计 45 道可答多跳题。开发过程中根据英文样例调整了向量权重。初版 M2 Recall@5 为 67.65%。这些是开发结果，不能当作正式测试或生成准确率。M1 与 M2 同时改变了语料范围、别名和排名方式，不能仅凭二者差值断言融合算法有效。

生成评估中，accuracy 含正确拒答，EM 与 token F1 仅统计可答题。UNKNOWN 代表拒答。wrong_assertion 是全题错误断言比例，conditional_wrong_assertion 以实际作答数为分母，零作答记为 null。unsupported_proxy 在实际作答中统计答错或未找到完整金标的比例。三者均为自动代理，不能替代人工事实核验。原文带行政后缀可能被严格 EM 判错，应保留原始输出复查。

## 多跳误差分析

检查开发集 M2 仅有的两次完整命中，发现 Purba Austagram 与 Austagram 共享一个词，Dashmina 的 Union 与 Upazila 同名。两条第二跳证据都能通过原问题中的地名词匹配到。当前算法只检索一次，尚未根据首跳发现的上级名称发起下一次搜索。下一阶段可把中间实体与起点同名、部分重名、完全不同名三类分开统计，检验图搜索是否改善最后一类。

## 模型连通性与推理检查

本次运行环境不能连接本机 HTTP 端口。Ollama 客户端的异常、重试、流式与路由行为使用模拟事件检查。本地生成试跑通过之前课堂报告的 llama.cpp 适配器直接加载 Gemma 4 E4B，取训练试点中每类第一题，用相同的前五条检索记录，提示换行替换为空格。CPU、1024 token 上下文、贪心解码、最多 8 个新 token。汇总见 results/baselines/smoke.json，逐题输出仅留在本地 results/runs/direct_smoke。仅用于确认生成可运行，不能估计整体准确率。常规 Ollama 实验请使用上面的命令独立运行。E5 需要另行下载，以上结果均未使用 E5。
