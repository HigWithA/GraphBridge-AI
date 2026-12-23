# 运行协议

按 docs/research.md 固定语料、模型、提示模板和上下文预算。每次运行记录 Git 版本、随机种子、数据版本、模块开关和逐题耗时，原始输出写入 results/runs/ 下独立目录。

## 第七阶段 · 400 题固定实验

在项目根目录运行。检索用 `.venv/bin/python -m experiments.formal`，再执行 `.venv/bin/python -m experiments.report results/runs/formal-test-search-0 results/formal`。检索表含 12 组，M0 仅为空对照。配对差按 district_id 成组有放回抽样 2,000 次，种子 57。区间仅反映本题库的抽样波动。

### Apple Silicon 正式生成

在项目根目录运行 `sh scripts/gpu.sh`。加 `--check` 只做小样本测试。运行期间不要切换分支。默认复用本机 Ollama，否则尝试启动原生服务。逐次检查 /api/ps 中同一模型的 GPU 分配量，纯 CPU、模型不符或流中断会报错。只对本次加载的模型申请卸载。防休眠随命令退出自动结束。

- 模型为 gemma4:e4b，显式传入 Gemma 对话模板，原始模式、温度 0、seed 57、生成上限 8、请求上下文 1024、批大小 256。服务端实际上下文以每次 usage.context_length 为准。短答案上限可能截断地名或引用，分析时应检查 done_reason。
- 测速复用先前 CPU 开发记录对应的 2 个问题、10 个题目与方法组合，结果写入 `results/runs/gpu-dev-*.json`。若存在 .local/bench7.out 则比较命中数和总时长。测速包含直接拒答与预热后的推理，不是纯 GPU 算力测量。
- 生成记录保存在 `results/runs/formal-gpu-7`。中断后重复同一命令续跑。自动汇总若有问题，执行 `.venv/bin/python -m experiments.report results/runs/formal-gpu-7` 单独重建。CPU 实验在 cpu-inference 分支，旧结果位于 `results/runs/formal-direct-7`，两者不可拼接。
- 通用 HTTP 入口 `.venv/bin/python -m experiments.formal --generate` 采用不同的模板与输出预算，不作为本次 GPU 正式数据。Web 工作台仍由本机 Ollama 调度，保留原有回答长度。

CPU 和 GPU 实验均包含 M0–M5 和三种消融。no_check 保留检索补查，关闭答案校验及其纠错。no_calibration 和 no_contrastive 分别去掉两个排序分量。按方法固定顺序运行，延迟可能受预热和缓存影响。

### 人工复核

只给评审看 review.csv，保留 code，不看 review-key.csv。核对问题、答案和证据。unsupported 填 1 表示含无依据断言，0 表示事实有依据。quote 记录原句或可核验来源，reason 说明判断理由。无证据闭卷题要查独立可靠来源。语言或证据无法核实时留空待审，拒答仅用于诊断。评审完毕后执行 `.venv/bin/python -m experiments.analysis results/runs/formal-gpu-7`。

每组从实际作答中等概率抽取最多 20 条用于估计条件幻觉率，额外诊断案例不计入。任何随机样本待审都会阻止输出估计。零作答组不估计幻觉率。自动错误率、证据缺失代理指标与人工判定分别报告。抽样数量有限，解读时一并注明分母和覆盖率。
