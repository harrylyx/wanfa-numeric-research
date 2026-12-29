# 万法归宗 r4（2026-12-29，隔离数值研究）
只在本研究目录实验。正式游戏及存档未迁移。先读 REPORT.md；上一级 references.md 是研究文献，round3/是冻结基础战斗及经济基线。gates.json 是本轮初始门槛，尚非产品批准数值。用户要求机制数量优先、名字后定，因此 A–G 为临时代号，旧学校名仅历史实验记录。

Python标准库，复制目录后执行（会覆盖实验同名输出）：
- python3 -B compare.py：旧流派锁定机制的开发/留出对照，8,512场，392普通。
- python3 -B generic.py：通用事件跨职业机制3,920场，独立新种子。
- python3 -B pool.py：3/5/7个机制池，固定双机制装备预算，2,520场，57个池（所有同大小子集）。
- python3 -B wash.py：实际定向洗练抽样6,986条。
- python3 -B wash-battle.py：560组配对实际战斗。
- python3 -B inbox.py：8h及90日批次压力协议，16路径。
- python3 -B economy-legacy.py --variant budget --start-seed 22001 --seeds 8 --days 90：旧职业机制和定向洗练/套装选择代理，32路径。
- python3 -B economy.py --variant budget --generic --start-seed 30001 --seeds 8 --days 90：同通用事件引擎，32路径。
注意：装备掉落的旧字段保留，只在通用战斗入口映射到稳定机制ID；长期代理选装逻辑仍有流派偏好，不能代表全套跨职业搜索。经济晚期还是冻结会话状态、12次实际战斗经验重放，非生产每帧回放。收件箱协议是独立实验未替换经济代理的背包；不要声称已完成整合。
- python3 -B pool-holdout.py：筛选5机制后再冻结新配置，3新队伍、3敌型（含ward_pack新机制）、8新种子、42有序双机制搭配，3,024场独立验证。
- python3 -B attribute-test.py：同预算额外2点不同属性，攻击基线，2,464场。
