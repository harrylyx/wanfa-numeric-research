# R9 研究入口

**不冻结，已按预注册停止。** [中文审查](REPORT.md) · [方案](PLAN.md) · [方法](DESIGN.md) · [判定](results.csv) · [失败清单](decision.json) · [原始数据](raw/)

本目录独立运行 Python 3.12 标准库，保留断言。candidate.json 指定七日路径的 R 全池和价格，不代表已通过。R7、R8 与网页工程均不写入。仅历史回归读取 R8 的研究快照和旧结果，协议校验读取 R6、R8 锁定材料。无需游戏服务或用户存档。

## 快速核验

从项目根运行，以下命令不重做筛选，不写研究数据。

```sh
cd docs/numeric-research/round9
shasum -a 256 -c reproducibility.sha256
python3 -B -m unittest -v regression edges acceptance hard transactions checks
python3 -B crosscheck.py
```

[核心测试](raw/final-tests.log)共 37 项。旧 31 项的交易夹具按新标价与自愿支付更新。新增满星回归及五项结构检查。crosscheck.py 从原始战斗重新计算压力胜率、强化成本对照的胜数与效率比、机制及真实穿装胜数和总耗时、两池全体冠军份额，校验白装枚举和清单。verify.py 会重新写入汇总，预期输出 STOP 74744 132535，程序正常退出表示完成拒绝判定。

## 复跑开发样本

建议在保留相对路径的副本执行。会覆盖该副本内结果，gzip 头时间、并行打印顺序与测试耗时可能变化。比较解压后的记录、汇总与经济 head，不把重跑后的字节直接套原清单。不要以优化模式关闭 assert。无留出、90 日批量入口。

```sh
python3 -B -m unittest -v regression edges acceptance hard transactions checks > raw/final-tests.log 2>&1
python3 -B budget.py
python3 -B study.py
python3 -B archive.py
python3 -B forge.py
python3 -B economy.py > raw/paths.log
python3 -B paths.py
python3 -B bounds.py
python3 -B diagnostic.py
python3 -B verify.py
python3 -B -c 'import crosscheck; crosscheck.audit()'
```

- prereg.sha256 固定门槛、样本、候选及历史协议。core.sha256 锁预算、引擎、七日策略和执行补录。study、archive、forge、paths 各自在相应原始样本启动前锁脚本。bounds、diagnostic、checks、verify、crosscheck 属于筛查后的代数计算、错误定位和核验，不改变选择。文件哈希提供一致性检查，不能独立证明登记时序。
- [样本表](samples.csv)中每一行是独立文件或文件内的历史/本轮分区，n 是每格重复种子数。74,744 包含历史对照，另有 132,535 场七日结算。预览、付款审计、单元测试不计入这两个数字。四路径使用同一世界种子做策略配对，不能当成四个独立世界。auditor 逐场核对，保留非回刷事件、每 4096 条的链摘要、各时点快照、全部预览和实付摘要及使用的随机域。复现完整回刷需要确定性重算。
- 胜数/时为 3600×胜数÷全部战斗及休息秒数，失败占时，基准零胜时比值留空。HP 为每场从开局至停表时的三人平均生命比例，死亡记零。角色码 0–6 依次是剑、雷、毒、体、召、医、阵，团队码和开关掩码按字符串读，保留前导零。机制与结构同用字母 B 时以字段区分。E 是召唤节点，alternate 是目标 E 的路径。
- 单格胜率使用 Wilson 近似区间，单格配对差按种子标准误，效率比用一阶近似。普通列为双侧 95%，adj_lo 为族内 Bonferroni 下界。压力网格与消融按共同种子聚类。全败、全胜、小分母和 4/12 对样本只可用于筛查。档案每格 4 对，冠军按同样本选取，存在乐观偏差。全败无票，空合格集合无可用份额。
- [逐门结果](results.csv)中 MET_DEV 仅表示满足开发点门，FAIL_DEV 表示未满足或无可计票构筑，UNTESTED 表示删项不可比或未进入验证。正式档案、独立道侣和灵宠价值、独立留出、30/90 日、两次无实质改进邻域均未认证。2.2 的三项分档诊断按本轮 PLAN 增列，R8 的混合与 1.6 两档结果仍单独输出。可行性按原要求检查每组是否存在胜率 ≥60% 的格，并同时给出符合的场景比例。
