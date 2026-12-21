# 数据目录

在项目根目录运行 `./scripts/data.sh`。已有完整缓存时可用 `./scripts/data.sh --offline`。Python 3.12 标准库即可完成处理。脚本会重建生成文件，保留原始输入。哈希异常时停止，避免覆盖修改过的缓存。

| 路径 | 内容 |
| --- | --- |
| sources.json | 四份原始文件的固定版本与 SHA-256 |
| raw/ | 下载的 JSON 原件 |
| pilot/ | 仅从训练集抽取的 20 题及其完整知识库 |
| corpus/geo.jsonl | 无答案标记的地理事实 |
| corpus/aliases.jsonl | 只有 Union 名称的英孟对照表 |
| processed/train.jsonl、dev.jsonl、test.jsonl | 评测器专用题目、干预和金标 |
| corpus/xquad.jsonl、processed/control.jsonl | 独立英文语料与问题 |

不要将 processed 的完整记录传给模型。使用 src.retrieval.dataset.public_input 生成单题视图。数据目录默认只提交清单、说明和许可。详见[实验协议](../docs/dataset.md)。
