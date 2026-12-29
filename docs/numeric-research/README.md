# 独立数学研究目录

当前按[七阶段方法论](METHODOLOGY.md)推进。见 [R10 阶段结果](round10/REPORT.md)、[实验约定](round10/PLAN.md) 和 [R9 反例](round9/REPORT.md)。旧规格、旧门和失败记录仍保留原义。

此前见 [R8 结构诊断与独立验收](round8/REPORT.md)及[复现入口](round8/README.md)。严格引擎回归通过，平衡与经济未通过冻结。

此前入口为 [R7 修复与验收](round7/REPORT.md)、[复现](round7/README.md) 和 [方法](round7/METHODOLOGY.md)。三轮均未通过冻结，下文保留早期模型说明。

- references.md：已打开并核实的论文、作者全文、可用方法和限制。
- MODEL_SPEC.md：可交付后续开发 Agent 的模型规范、公式、单位、参数、硬约束与验收。
- parameters.json：冻结的候选实验参数，不是正式生产值。
- RESULTS.md：真实模拟结果和失败门槛，明确哪些不可直接上线。
- research.py / inventory_check.py：只依赖Python标准库，隔离研究模型。
- combat-raw.csv / 各矩阵、probability、gear、economy、inventory CSV：原始行可复查。
- baseline-*.json/csv：保留失败基准而非覆盖历史。

复现：进入本目录运行 python3 -B research.py --section all，再运行 python3 -B inventory_check.py。单段可使用 --section probability/combat/economy/transfer（transfer依赖combat产生 calibrated-difficulty.json）。
重要：该模型不是现有网页使用的生产战斗引擎。尚未完成测试门；当前结果用于决定下一阶段重构方案。任何实现必须把生产引擎与数值模拟器统一，并且用真实代码重新验收，不直接拿这些候选公式塞入 UI。

第二候选结构与材料反推：python3 -B candidate2.py > candidate2-results.json；python3 -B candidate_economy.py > candidate-economy-run.log。两者同样仅在当前目录写 CSV，不触碰生产。参数字典 PARAMETER_DICTIONARY.md；RESULTS.md 第6、7节记录未通过的结果。
