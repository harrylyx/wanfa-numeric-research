# R10 复现入口

[阶段报告](REPORT.md) · [七阶段方法](../METHODOLOGY.md) · [初始约定](PLAN.md) · [小样本迁移登记](TRANSFER.md) · [原始表](raw/)

从项目根用 Python 3.12 标准库运行。保留断言。以下命令不覆盖已有结果。

```sh
cd docs/numeric-research/round10
shasum -a 256 -c reproducibility.sha256
python3 -B -m unittest -v test_r10
python3 -B audit.py
python3 -B reproduce.py
```

逐阶段运行可用 `python3 -B run.py 3 /tmp/wanfa-r10-stage3`，数字 1–7 表示运行至指定阶段，选择空目录。脚本按顺序核对锁、运行断言并写表。完整复跑建议使用 reproduce.py，临时目录自动清理。audit.py 只读已存明细。顶层汇总见 [audit.json](audit.json) 和 [独立样本结果](raw/summary.csv)。

实现依次为 foundation、clockwork、archetypes、loadout、matrix、access、transfer。锁链保留范围为初始约定、方法版本、模型、阶段实现和迁移样本。散列检查只验证内容一致性。protocol.sha256 绑定总方法文件，后续更新该文件时应使用本轮封存副本重现。旧方法见 method-before.md。初版时长误用净战斗秒数的结果保留在 correction，旧逆序加总的代码与锁保留在 correction/order。两次均属工程纠错，未更改设计和门槛。

原始表中 ms 为战斗毫秒，rate 为含休息的每小时通关数，score 在 stress 任务中为无减员承压上界，其余为 rate。raw/transfer.csv 的 stress 行 incoming=0 指求边界时无伤计时的输入，实际最高压力见 all_best。pattern 六位 A/V 只描述六个槽的可选词，固定部分另算。机制代号 M/K/S 与 R9 的代号无一一映射。标签时间是假设条件下的等待分布，和完整经济存档试验分开。
