# 运行协议

按 docs/research.md 固定语料、模型、提示模板和上下文预算。每次运行记录 Git 版本、随机种子、数据版本、模块开关和逐题耗时，原始输出写入 results/runs/ 下独立目录。

## 第七阶段 · 400 题固定实验

在项目根目录运行。检索用 `.venv/bin/python -m experiments.formal`，再执行 `.venv/bin/python -m experiments.report results/runs/formal-test-search-0 results/formal`。检索表含 12 组，M0 仅为空对照。配对差按 district_id 成组有放回抽样 2,000 次，种子 57。区间仅反映本题库的抽样波动。

本机已有直读权重的实验保存在 `results/runs/formal-direct-7`，通过 `tail -1 .local/answer7.log` 查看进度。仅当进程已经停止，才用 `caffeinate -i sh .local/answer7.sh` 续跑。依赖本机未纳入 Git 的适配器。脚本正常跑完后自动汇总。若只有后处理出错，可单独执行 `.venv/bin/python -m experiments.report results/runs/formal-direct-7`。

独立的 Ollama HTTP 复现实验可用 `.venv/bin/python -m experiments.formal --generate`，随后执行 `.venv/bin/python -m experiments.report results/runs/formal-test-answers-0`。该运行与直读权重版分开，不能拼接。两者均包含 M0–M5 和三种消融。no_check 保留检索补查，关闭答案校验及其纠错。no_calibration 和 no_contrastive 分别去掉两个排序分量。按方法固定顺序运行，延迟可能受预热和缓存影响。

### 人工复核

只给评审看 review.csv，保留 code，不看 review-key.csv。核对问题、答案和证据。unsupported 填 1 表示含无依据断言，0 表示事实有依据。quote 记录原句或可核验来源，reason 说明判断理由。无证据闭卷题要查独立可靠来源。语言或证据无法核实时留空待审，拒答仅用于诊断。评审完毕后执行 `.venv/bin/python -m experiments.analysis results/runs/formal-direct-7`。

每组从实际作答中等概率抽取最多 20 条用于估计条件幻觉率，额外诊断案例不计入。任何随机样本待审都会阻止输出估计。零作答组不估计幻觉率。自动错误率、证据缺失代理指标与人工判定分别报告。抽样数量有限，解读时一并注明分母和覆盖率。
