# GraphBridge AI v0.5.0　学习排序与证据校验

## 使用和复现

运行环境沿用 v0.4，仓库包含默认权重。准备 Geo 数据后，在根目录执行以下命令。前两行分别查看 M4 路径与 M5 的校验结果，第二行需要本机 Ollama。

```sh
.venv/bin/python -m scripts.chat 'Which district does Baramchal Union belong to?' --mode M4 --retrieve-only
.venv/bin/python -m scripts.chat 'Which district does Baramchal Union belong to?' --mode M5
.venv/bin/python -m scripts.train_calibration
.venv/bin/python -m scripts.build_stress_data
.venv/bin/python -m experiments.run_fewshot
.venv/bin/python -m experiments.run_ablation
.venv/bin/python -m experiments.run_baselines --split dev --retrieve-only --all-modes
```

重新训练会替换 src/calibration/weights.json。重启服务后加载。最后一条命令只运行 M1–M5 的检索部分。去掉 --retrieve-only 后会生成 M0–M5 回答，建议先用 --split pilot --limit 2 检查。正式测试未开放。POST /api/retrieve、/api/chat 和 /api/chat/stream 沿用 M3 的参数，mode 可选 M4 或 M5。新模式只支持 geo，默认仍为 M2。M5 会先发送检索记录，等待校验完成再发最终文本。历史草稿仅供审计，界面应显示 answer 和 citations，不能把 raw 当作最终答案。

## M4 如何训练

取每个问题可见文档的混合排名前 15 条，保留 Union 起点。特征依次为最大值归一化 BM25、概念向量余弦、地名及别名的字符序列相似度、同语言、首跳目标类型匹配、按预期深度和相似度估计的逆路径成本、是否具备后续连接。默认权重只使用 concept 编码器训练，切换 E5 需另作验证。

标签只在训练时构造。首条金标文档为正样本，每题最多取 4 条高排名错误起点为困难负样本。不可答题仅贡献负例，空候选题没有梯度。200 道训练问题共 826 个点式样本、536 对正负样本。逻辑回归最小化二元交叉熵，成对线性重排器使用间隔 0.5 的 hinge 损失。两者 L2 系数均为 0.01，训练 18 轮，初始学习率 0.16，默认种子 57。按 30.5 倍 RRF 分数、逻辑回归输出和成对模型线性分数的和排序。取前 5 个入口交给图搜索。分数仅用于排序，不代表回答正确概率。

## M5 如何验证

找不到路径时最多补检一次，把候选池从 15 扩到 60，入口数从 5 扩到 20。未识别的英文地名至少 6 字符、相似度阈值 0.81 以上只有一个候选且仅差一次编辑时才尝试替换。实际解释见 graph.effective_question。引用和答案只对解释后的问题成立，自动拼写改写可能误判用户原意。冲突、断链或预算不足时返回 UNKNOWN。

对完整路径，校验器从返回的文档重新解析边并核对顺序、类型、终点和引用。允许英文层级后缀。答案正确但引用不全时，按路径文档 ID 补齐后复查。答案不支持时最多重新生成一次，再失败则拒答。history 保留原输出，retry_count 统计重生成次数。该规则只覆盖受控地理短答案，无法识别知识库自身的系统性事实错误。

## 实验边界

- [小样本](../results/learning/fewshot.json)按标注问题数采样，种子为 17、37、57、77、97。各种子内用同一打乱顺序的前缀。指标为 85 道可答开发题的候选起点首位命中率。零样本是过滤非 Union 后的 RRF 排名，77/85。5、10、20、50、200 题组均为 85/85，五次重复的总体标准差均为零。单独使用任一学习模块也满分，现有模板不足以证明二者叠加或增加样本的收益。
- [检索与消融](../results/learning/ablation.json)使用 100 道开发题。M3、M4、M5 都找齐了 45/45 条两跳链。no_traversal 保留学习起点和原 M2 候选，关闭沿边扩展后为 2/45。该对照仍使用图连接特征。检索成功不能替代生成正确率。
- stress 为开发集变体，每类 10 题，共 70 题，非独立来源。resolved 要求可答题路径完全匹配，或不可答题未返回完整路径。M5 可恢复 7/10 道拼写扰动，关闭别名后为 0/10。近名、分支、无关关系、冲突、缺失实体五组分别处理正确 10/10。无关关系因句式不匹配被解析器忽略。
- fault 为 10 道题各构造四类模拟草稿，分别对完整、无校验、无纠错三组回放。故障样本由评测代码构造，校验器无权访问金标。safe_output 将拒答也计为安全，需要同时查看作答覆盖率。该实验验证程序行为，不能估算模型真实幻觉率。
- [真实生成试跑](../results/learning/smoke.json)只取训练试点的 4 道正常题，直接加载本机 Gemma 4 E4B、CPU、最多 8 个新 token。3 份草稿引用缺失或不全。两个两跳样例都只引用第二条，校验后引用完整。去引用后的原始严格 EM 为 1/4，另三道含正确行政后缀，规范化后为 4/4。该差异来自格式处理。HTTP 端口在执行环境中不可达，接口使用模拟响应测试。

所有聚合项的 n 为各指标分母。fault_precision 和 fault_recall 针对首稿答案或引用错误，首稿真值允许正确行政后缀。correction_success 要求有缺陷的草稿最终答对且引用集合正确。citation_precision 和 citation_recall 在可答题上计算，无引用计零。raw_em 对最后一次未规范化的模型文本去除引用后评分。完整实验记录保存在本地 results/runs 下。
