# GraphBridge AI · 正式 GPU 实验 7

2026-12-23 完成。Geo 测试集 400 道题，每题运行 M0 至 M5 及 no_check、no_calibration、no_contrastive，共 3,600 条记录。部分记录由规则直接拒答，记录数不等同于模型调用次数。

## 如何使用

- 先看 [gpu-audit.csv](gpu-audit.csv) 中的九组结果。strict_hits 与 suffix_adjusted_hits 分别统计严格匹配和忽略行政后缀的命中数。
- [metrics.csv](metrics.csv) 和 [summary.json](summary.json) 保存详细指标，[paired.json](paired.json) 保存配对比较。五张 SVG 展示完全匹配、消融、覆盖率、拒答及延时。
- [manifest.json](manifest.json) 与 [protocol.json](protocol.json) 保留原始环境、参数和输入摘要。模型为 Gemma 4 E4B，默认概念向量，种子 57，最多生成 8 个 token。实验清单记录的起始提交为 207e77f，GPU 代码见 cabcd91，核验脚本见 3939406。复核代码请以清单中的哈希为准。
- [predictions.jsonl.gz](predictions.jsonl.gz) 是逐题记录的无损压缩副本，含模型输出、证据和耗时。按 id 与 method 联合定位。评估时应将本次测试结果与训练数据隔离。

在本目录执行以下命令检查文件并读取首条记录，不会覆盖运行目录。

```sh
shasum -a 256 -c SHA256SUMS
gzip -dc predictions.jsonl.gz | shasum -a 256
python3 -c 'import gzip,json; f=gzip.open("predictions.jsonl.gz","rt",encoding="utf-8"); print(json.loads(next(f)))'
```

解压后的 predictions.jsonl SHA-256 为 `109a55e069544bf9f1f4c8f94b0d3e9bdfe05a467bc9e79bb47e0ecde8402cff`。盲评表、对应密钥、锁文件和运行状态未纳入公开归档。

## 数据来源

Geo 由 Nuhil Mehdy 与贡献者的 [Bangladesh GeoCode](https://github.com/nuhil/bangladesh-geocode/tree/c4b950b5cd2a65d42d75b12f7fad459e12777df6)（[MIT](../../../data/LICENSE.geo)）派生。上游为 Bangladesh Bureau of Statistics 和 UN OCHA 的 [COD-AB](https://data.humdata.org/dataset/cod-ab-bgd)，按 [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/) 署名。项目筛选、规范化地名，生成模板问题并模拟缺失及冲突。干扰证据和模型回答不得作为真实地理资料引用。详见[数据说明](../../../docs/dataset.md)。
