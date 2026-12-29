# R11 三人装备研究

[结论](REPORT.md) · [事前方案](PLAN.md) · [判定](raw/decision.json) · [数据](raw/)

Python 3.12 标准库与 clang++ C++17。保持断言开启，从项目根运行以下只读检查。完整复现使用临时目录和其中临时生成的二进制，不写入历史目录，不读取存档。

```sh
cd docs/numeric-research/round11
shasum -a 256 -c reproducibility.sha256
python3 -B -m unittest -v test_structure
python3 -B reproduce.py
```

- protocol.sha256 登记原规则与新样本生成器，probe.sha256 固定三人装备适配和时钟观察字段，search.sha256 锁定求解器，fixed.sha256 锁定开发胜者、回归和迁移脚本。哈希证明内容一致性，不能证明第三方时间。audit11.py 对结果独立重算分组选择、固定策略一致性及旧装反例。完整复跑比较 16 份原始数据，测试日志单独保存并重新核验通过。
- gear.py 只读引入 R10；observed.py 是 R10 时钟的研究副本，增加伤害来源、全员触发、逐人死亡、屏蔽输出和实付比例。原规则每次 Python 完整对照会核对旧模型返回的全部字段。按实付缩放使用观察副本为参照。solver.cpp 只判断减员前的完成情况，提前计算三人各自的第一次致死脉冲。2 秒内人人至少有一次行动，盾在第一次受击后至下一次受击前生效，2 秒周期的道侣同刻先行动。全队未减员时没有治疗或攻速变化，原伤害事件序列固定。只允许击杀时刻不晚于致死脉冲。职业、治疗、慢速行动或承伤规则改变后不能沿用这个捷径。
- 先抽 256 组固定配装 × 4 面板 × 3 任务，对照全部完成用时与不可行标志；再逐一回放节点分组各任务的最优代表，按面板去重共 2129 个。详见 [抽查](raw/differential.csv)、[分组回放计数](raw/checks.csv)、[单测](raw/tests.log) 和 [复跑](replay.log)。分组以实际面板等价去重，保留字典序第一代表。所有最优仅指本轮规定的槽位、词池、节点和站位。
- base 为 30 层同级，high 只改攻坚为 180 甲，old 为 30 层穿 20 级，linked 是 old 的预定实付对照。nodes 和 choices 的 ms 含休息，零为不可行。controls、opportunity、lag、boundary 的战斗 ms 不含休息。scope 的 K2 指恰有两名 K 佩戴者，nodes 中的 K2 则指某一名佩戴者有二件节点。M0、K0、S0 为禁用后重选。mixed 含至少两种节点，triple 为三人同种，noRepeat 允许散件，distinct3 为三人全不同且无散件。新样本 flags 依清群、攻坚、承压排列，C 全员胜、D 减员胜、L 未击杀。不可行开发分组没有代表，不在未见参数中补选。
