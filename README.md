# GraphBridge-AI

**面向低资源语言的多跳检索增强推理与幻觉抑制系统研究**

Multi-Hop Retrieval-Augmented Reasoning and Hallucination Mitigation for Low-Resource Languages

研究问题是，当孟加拉语问题所需的证据分散在不同语言的文档中时，图搜索与证据校验能否在保持作答覆盖率的同时减少无依据的回答？

当前版本 v0.5.0 提供本地环境检查页、FastAPI 接口、模型探测和自动测试。支持闭卷、单语检索和跨语言混合检索三种问答模式。M3 现支持行政区划知识图谱与多跳路径搜索。详见[研究设计](docs/research.md)和[开发计划](docs/roadmap.md)。

## M4 学习排序与 M5 证据校验

使用 Geo 数据与随仓库提供的权重。启动 Ollama 后运行以下示例，添加 --retrieve-only 可单独查看检索路径。

```sh
.venv/bin/python -m scripts.chat 'Which district does Baramchal Union belong to?' --mode M5
```

[训练、校验机制、压力测试与实验边界](docs/methodology.md)

## M3 多跳检索

```sh
.venv/bin/python -m scripts.chat 'Which district does Baramchal Union belong to?' --mode M3 --retrieve-only
```

预期路径为 Baramchal → Kulaura → Moulvibazar。详见[搜索策略、接口与实验结果](docs/graph.md)。

## 基线问答

完成下方数据准备后，在项目根目录运行。第一行只检索，不需要启动模型。第二行需要 Ollama 提供本地生成服务。

```sh
.venv/bin/python -m scripts.chat 'কুশখালী ইউনিয়নটি কোন উপজেলায় অবস্থিত?' --retrieve-only
.venv/bin/python -m scripts.chat 'কুশখালী ইউনিয়নটি কোন উপজেলায় অবস্থিত?'
```

[接口、实验命令和指标](docs/baselines.md) · [开发集检索汇总](results/baselines/dev.json)

## 数据准备

运行 `./scripts/data.sh` 生成 700 道基于真实地名的模板题、3683 条地理事实，以及独立的 XQuAD 英文对照集。缓存已齐时可加 `--offline`。详见[数据说明](docs/dataset.md)和[目录约定](data/README.md)。

![地理题可答与拒答分布](results/data_statistics/distribution.svg)

## 本机运行

在 PyCharm 中直接运行根目录的 `run.py`，它会优先使用项目的 `.venv`。也可以在项目根目录执行以下命令。

```sh
.venv/bin/python run.py
```

浏览器打开 [环境检查](http://127.0.0.1:8000/) 或 [API 文档](http://127.0.0.1:8000/docs)。仅监听本机。启动 Ollama 后点击“重新检查”。页面只查询模型列表，生成能力需单独验证。

## 新环境安装

使用 Python 3.12、uv、Node.js 22 以上和 npm。在 macOS 或 Linux 的仓库根目录运行以下命令。

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
npm --prefix frontend ci
./scripts/check.sh
```

检查脚本先编译 TypeScript，再测试界面状态与后端路由，最后查询本机模型列表。修改前端代码后用 `npm --prefix frontend run build` 重新编译。PyCharm 的代码提示可使用项目内的 `.venv/bin/python`。

## 可选的模型验证

默认连接 `http://127.0.0.1:11434` 上的 `gemma4:e4b`。可用环境变量 `GRAPHBRIDGE_OLLAMA_URL` 和 `GRAPHBRIDGE_MODEL` 覆盖。若缺少模型，可在启动 Ollama 后执行 `ollama pull gemma4:e4b`。

```sh
.venv/bin/python run.py --check
.venv/bin/python -m scripts.probe_model
```

前者显示服务与模型列表状态，后者加载模型并要求它只输出 7 + 5 的结果。若 API 可用但模型离线，仍可运行测试和查看页面。

## 目录

| 路径 | 用途 |
| --- | --- |
| backend、frontend | FastAPI 与 TypeScript 环境检查页 |
| src/generation | 本地模型连接检查 |
| src/retrieval、graph、calibration、verification | 预留的检索、搜索、校准和证据校验模块 |
| data、experiments、results | 数据说明、实验协议、结果记录 |
| tests、scripts | 自动化测试和运行工具 |
| docs、paper | 研究设计、开发计划及课程论文材料 |

[本机验收记录](docs/validation.md)
