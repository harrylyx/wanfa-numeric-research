# 万法归宗 · 数值设计研究

研究三人队伍和灵宠在无限塔中的装备构筑、战斗分工与刷宝效率。当前进度为 **R14 治疗时机与选人**。下一步先研究一次治疗何时会让队伍多挨一轮攻击。整体数值尚未收敛。

**[给下一位 AI 的交接文档](HANDOFF.md)** · [R14 报告](docs/numeric-research/round14/REPORT.md) · [研究方法](docs/numeric-research/METHODOLOGY.md) · [结果摘要](docs/numeric-research/round14/raw/) · [从头复现](REPRODUCE.md)

## 从这里开始

```sh
gh repo clone harrylyx/wanfa-numeric-research
cd wanfa-numeric-research
python3 -B tools/check_handoff.py
```

建议 Python 3.12。快速检查只用标准库，仓库不需要任何数据附件。若要在临时目录重算 R14，运行 `python3 -B tools/check_handoff.py --replay`。成功末行是 `R14 handoff OK | local=True | formal=False`。这表示复现了研究结果，完整候选仍未获验收。

## 目前最重要的发现

同级反应盾队面对每秒 24.5 原伤时，原规则治疗四次，刚好在第 26 秒抢先击杀。新规则治疗五次，没有任何过量治疗，但同一时刻敌人还剩 4.407 生命，主角因此阵亡。[逐次行动记录](docs/numeric-research/round14/example.csv)

新策略改善了原九例中七例的连续安全上限，另外两例持平。它也让四个原本能打赢的压力格退化。第二名治疗在部分困难路线有用，第三名治疗在 432 次同条件配对中没有增加全员完成次数。下一轮应同时评估保命和击杀速度。[R15 接手任务与验收边界](HANDOFF.md)

## 按问题阅读

|轮次|问题|结论和入口|
|---|---|---|
|R14|什么时候治疗，治疗谁|[六种规则与多治疗对照](docs/numeric-research/round14/REPORT.md)，局部通过，暂不替换默认规则|
|R13|分流、招架与治疗值不值得牺牲攻击|[九个反例](docs/numeric-research/round13/REPORT.md)，较低压力也有可能先减员|
|R12|旧装备能否低价获得满额破甲，反应盾是否必带|[分段计价与协防](docs/numeric-research/round12/REPORT.md)，采用 capacity 子目录的重构方案|
|R10–R11|预算、装备、同类堆叠、固定路线|[单人穿装](docs/numeric-research/round10/REPORT.md)与[全队穿装](docs/numeric-research/round11/REPORT.md)，保留跨级与硬锁失败|
|R7–R9|引擎正确性、经济闭环与整体可行性|[R7](docs/numeric-research/round7/REPORT.md)、[R8](docs/numeric-research/round8/REPORT.md)、[R9](docs/numeric-research/round9/REPORT.md) 均有未过的冻结条件|
|早期至 R6|原始规格、实验与独立审查|[历史入口](docs/numeric-research/README.md)、[R6 审稿](docs/numeric-research/CODEX_REVIEW_R6.md)、[参考文献](docs/numeric-research/references.md)|

## 数据按需生成

仓库保留生成脚本、固定参数、随机种子、原始登记、结果摘要和[下一轮的 21 个反例](tools/r15-cases.csv)。大体积逐战表和交易轨迹在本地生成。旧报告中的明细链接指向生成后的相对路径，精简版未附带这些文件。历史整轮校验清单留作对照，直接在精简目录执行整轮校验会报告缺失。

```sh
# 临时复算 R14，并保留输出以供分析
python3 -B tools/rebuild.py 14 --out rebuilt/r14
# 从基础预算重跑 R10–R14，需要 clang++ 支持 C++17
python3 -B tools/rebuild.py current --out rebuilt/current
```

新建的输出目录下会有完整的 `docs/numeric-research/` 相对结构。脚本拒绝覆盖已存在的目录。不加 `--out` 时仅在临时目录运行。历史 R7–R9 另有独立入口，详见[复现顺序与种子](REPRODUCE.md)。无需先花时间重跑历史长线。

本仓不附带正式网页游戏、素材、用户存档或真实玩家数据。旧文档中的生产路径仅供对照。研究结论无法证明游戏是否好玩。公开副本的本机路径处理与摘要变化见[发布记录](publication-changes.json)。
