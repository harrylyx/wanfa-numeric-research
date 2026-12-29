# 万法归宗，第三轮数值候选（隔离实验）
本目录不是生产代码，不应直接替换游戏引擎。请先读 REPORT.md（证据与结论）、MODEL_DELTA.md（工程规格）、gates.json（预先冻结的候选目标，尚未获产品批准），再查看原始 CSV 和 JSON。上级目录 references.md / MODEL_SPEC.md 为论文来源及总规格。
Python 3 标准库即可。所有操作限定本目录；脚本会覆盖同名实验输出，建议复制本目录再复现。
- `python3 -B fit.py`：54个共享压力参数候选和独立留出战斗矩阵。锁定开发选择后才运行留出。
- `python3 -B verify.py`：样本重放、同级极端层数、换装/策略配对、同种子1小时。
- `python3 -B focus.py`：定向单件收集概率递推及蒙特卡洛。
- `python3 -B economy.py --variant current --start-seed 11001 --seeds 4 --days 90`：原始第三轮经济。
- `python3 -B economy.py --variant flow --start-seed 11001 --seeds 4 --days 90`：按有效战斗时间校正流速的经济。
- `python3 -B economy.py --variant depth --start-seed 14001 --seeds 8 --days 90`：深度品质加成（以保存CSV seed列为最终实际种子）。
- `python3 -B economy.py --variant budget --start-seed 16001 --seeds 8 --days 90`：材料配置、一次教学奖、继承候选。
- `python3 -B settest.py`：独立新增四件套机制与定向集齐实验；不属于锁定战斗和经济主候选。
参数由脚本读取 parameters.json；parameters-combat-lock.json 是锁定时不含后续经济字段的参数副本。reproducibility.sha256 核对文档、脚本、配置与结果。
- `python3 -B inventory.py`：独立16路径收件箱保护、严格支配、溢出停止与UID守恒测试，输出 inventory-results.json；不属于长期经济预算路径。
