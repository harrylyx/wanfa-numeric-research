# 万法归宗 Round 6：收敛候选（研究目录）
先读 REPORT.md、FINAL_CANDIDATE.json、SPEC.md；长期方法论在 ../METHODOLOGY.md。
以下运行均用Python标准库、在本目录产生CSV；建议复制整个目录后执行。开发记录及失败全部保留，不因最终候选删除。

## 核心复现
- python3 -B engine-tests.py：连续事件时间推进、336例逐项同种子复演、极端同级、独立时钟fixture。
- python3 -B extreme.py：对数域极端等级上下界证明（只判定有严格界限的全低/全高案例）。
- python3 -B fit6a.py / fit6b.py / fit6c.py / fit6d.py：四轮开发结构/参数探索，固定输入。6a首次汇总闭包错误已基于原始行修正，代码现正确。
- python3 -B qd6.py / qd6b.py / qd6c.py：开发构筑覆盖，先高配天花板后机制散件同预算组合。
- python3 -B holdout6.py、python3 -B qd6-holdout.py：原始独立留出，部分失败，保留。
- python3 -B highpressure-dev.py、python3 -B highpressure-holdout.py、python3 -B qd6-high-holdout.py：新增明确的可选高压挑战，固定统一倍率和新种子。未改变原1.6倍率记录及失败。
- python3 -B mech6.py、python3 -B mech6-holdout.py：同预算五通用机制各跨职业、相对收益与代价，最终留出用新种子。
- python3 -B role-viability.py、python3 -B rescue-dev.py、python3 -B rescue-holdout.py：普通/进阶角色独立可行构筑及可选四件F救援姿态，真实丢失原输出动作。
- python3 -B micro.py：锁定C1_heal附近两类±2%开发稳健性扰动（确认不值得继续调整，未用原留出拟合）。
- python3 -B concentrate.py：同预算定向词条合并边际，旧初筛S1；最终经济用真实战斗预览判定。
- python3 -B journey-tests.py：端到端同种子/领取幂等/保护/容量停刷及恢复/替代装备传参回归。
- python3 -B economy.py --variant budget --generic --start-seed 56001 --seeds 8 --days 90：最终32条旅程、各1h/8h/1d/7d/30d/90d。当前版本还会产生新增批次摘要字段；与已保存结果相同战斗/经济规则。运行时的确切源快照 economy-final-in-progress.py / archive-final-in-progress.py，后续增加摘要/恢复不改变未触发容量的经济。切勿覆盖既往筛查数据。
- python3 -B archive-benchmark.py：实际主动玩家56001 90日整条复演与旧结果 ledger_hash/wins/cold相等，分页、摘要性能。
- python3 -B archive.py、python3 -B focus.py：归档协议与定向保底概率。

screening/s1/ 保存较早S1/旧随机洗练16条90日；screening/invalid-preview/ 保存因预览装备传参bug的中止结果，不纳入评估。模型范围：正式游戏未接入，玩家体验/IndexedDB并发尚未验证。
- cd auto-push-check && python3 -B check.py：新增固定装备普通自动推进对照，4种子×2政策×8h/24h/7d、实际失败回刷/状态与账本检查。
