# AI 接手指南 · 从 R14 继续

**当前任务是 R15，判断什么时候值得放弃一次治疗，保留攻击来避免下一轮来伤。** 优先做小型、有对照、可复现的机制实验。R14 的候选仅通过局部检查，尚未成为默认策略。仓库只包含数值研究，不含网页游戏、素材或真实存档。对生产代码的旧审查只适用于当时版本。

## 可以直接交给下一位 AI 的任务

> 先读 HANDOFF.md、docs/numeric-research/METHODOLOGY.md、round14/PLAN.md 和 round14/REPORT.md，再运行 python3 -B tools/check_handoff.py --replay。请在 docs/numeric-research/round15 新目录开展研究，先固定原反例、对照、输入、种子、停止规则和验收标准。验证能否仅用决策时可观察的信息，减少因治疗拖长战斗造成的额外受击，并保留高压救场价值。保留原七成线、用满缺口并按来伤选人、去治疗全额攻击，以及单、双、三治疗的等预算对照。整趟不可免费换装或按结果重选。先做小样本因果实验，再决定是否需要新独立参数。给出代码、单元测试、原始结果、失败反例和中文结论。不要改写历史或放宽门槛。未确认稳定前不扩展职业、装备和经济，不变更生产代码、存档，不擅自发布。

## 1　先确认跑的是哪一版

从仓库根目录执行。建议 Python 3.12、macOS 或 Linux，使用标准库，保留断言。R14 不需要编译器。完整重跑 R11、R12 另需 clang++ 和 C++17。

```sh
python3 -B tools/check_handoff.py
python3 -B tools/check_handoff.py --replay
```

第一条按原清单验证 R7–R14 留存的 582 个文件，明细标为待生成，另验 5 项 R14 测试、汇总表和关键反例。成功末行应为 `R14 handoff OK | local=True | formal=False`。第二条在临时目录重建 R14 全部八份结果，对照冻结摘要并重新提取 21 个反例，预期 `8 raw outputs matched`。无需先跑早期 90 日模拟。不要在已有 raw 目录中直接执行生成命令。R14 入口以独占创建模式写入；部分旧轮入口会覆盖原表。

**拿到明细**　运行 `python3 -B tools/rebuild.py 14 --out rebuilt/r14` 后，读取 `rebuilt/r14/docs/numeric-research/round14/raw/`。只需要接手时，用[反例清单](tools/r15-cases.csv)即可。需要从基础数学重算时，使用 [current 入口](REPRODUCE.md)。精简仓库中不直接运行各轮 reproduce.py、audit.py 或完整 shasum，它们假定原始表都在。历史报告的原表链接须在重建后打开。

**路径约定**　下文的轮次目录均在 [docs/numeric-research](docs/numeric-research/) 下。该目录的 README 和 MODEL_SPEC 属于早期研究，优先用本指南、[现行方法](docs/numeric-research/METHODOLOGY.md)及各轮 PLAN、REPORT 判读。R6 名为 FINAL 的候选仍是历史方案。

## 2　研究目标和代码地图

方向是主角、两名独立道侣、灵宠、无限塔和六槽装备构筑。不同任务应有值得牺牲其他能力去换取的打法。评价时允许禁用机制后重新寻找同预算最强替代，但一套打法出发后固定走完路线。不要人为按职业封锁词缀。无真实玩家数据，不声称好玩、留存或付费表现。

|想查什么|优先读哪里|容易误用的地方|
|---|---|---|
|基础预算及跨等级|[R10 foundation.py](docs/numeric-research/round10/foundation.py)、[loadout.py](docs/numeric-research/round10/loadout.py)|普通攻击、生命、减伤、可转移治疗不能重复计价|
|合法物品、队伍和阵位|[R11 gear.py](docs/numeric-research/round11/gear.py)、[R12B design.py](docs/numeric-research/round12/capacity/design.py)|每人六件，三人 18 个独立物品。R12 根目录是均分失败版，采用 capacity 子目录|
|伤害分担和攻击时钟|[R12B arena.py](docs/numeric-research/round12/capacity/arena.py)、[R13 careers.py](docs/numeric-research/round13/careers.py)|有治疗后必须用事件时钟。R11、R12 的首死加速算法无法直接沿用|
|治疗与队伍选择|[R14 policy.py](docs/numeric-research/round14/policy.py)、[engine.py](docs/numeric-research/round14/engine.py)、[与 R13 差异](docs/numeric-research/round14/engine.diff)、[六套装备](docs/numeric-research/round13/experiment.py)|警惕多个目录有同名模块。用独立 Python 进程启动，不把整棵目录塞入 PYTHONPATH|
|实验、汇总、复现|[study.py](docs/numeric-research/round14/study.py)、[audit.py](docs/numeric-research/round14/audit.py)、[test_heal.py](docs/numeric-research/round14/test_heal.py)、[reproduce.py](docs/numeric-research/round14/reproduce.py)|新轮显式绑定旧依赖和新输出路径。不要把导入 R14 的 ROOT 或 OUT 当成本轮输出|
|历史硬门和经济风险|[R6 审稿](docs/numeric-research/CODEX_REVIEW_R6.md)、[R7 失败](docs/numeric-research/round7/REPORT.md)、[R8 结构](docs/numeric-research/round8/REPORT.md)、[R9 停止](docs/numeric-research/round9/REPORT.md)|旧 11 属性、5 机制、7 职业及长期经济验收仍未被当前简化模型覆盖|

### 保持这些语义

- 行动周期依次 1500、1800、2000 毫秒，灵宠每 4000 毫秒，敌人每 2000 毫秒。相同时间先三人按位置，再灵宠，再敌人。击杀可免掉同刻敌方脉冲。上限 70 秒。每场胜利休息 3 秒。111 指清群、攻坚、承压各一次，场间恢复。base 为 30 层同级，lag 为 30 层穿 20 级装。
- 装备 M 分击、K 破甲、S 受击后反应盾。两段预算分开按物等实付。R12B 的 0/1/2/12 表示原站位、第一或第二道侣、两人协防。协防按开战等效生命分担，个人多承担的份额扣本人输出。无免费盾。
- L 分流、T 招架、H 治疗是可在任意位置使用的动作原型，字母顺序为主角、第一道侣、第二道侣。每第三击才有机会，H 消耗扣完协防后半次攻击，若跳过则全额攻击。攻击根和派生伤害不得回调成无限触发。H 的受益人必须存活。
- AF 为原规则，七成血线内选生命比例最低者。BR 要求缺口能用满整笔，再选下次来伤相对现有生命与盾压力最大者。其余四项交叉对照见 [R14 登记](docs/numeric-research/round14/PLAN.md)。S、T 与 H 的时序不可互换。

## 3　R15 的最小反例清单

1. 从 [R14 example.csv](docs/numeric-research/round14/example.csv) 和 [生成脚本](docs/numeric-research/round14/example.py) 起步。同级 shield，HLT 或 HTL，每秒原伤 24.5。AF 治疗四次，在 26000 毫秒先杀敌，BR 治疗五次，敌人还剩 4.406976 生命，主角在 26000 毫秒阵亡，队友 27000 毫秒击杀。把同装 H-- 和压力 24 留作对照。治疗用满仍可能造成减员。
2. [focus.csv](docs/numeric-research/round14/raw/focus.csv) 是原九例 × 六策略。BR 的连续上限七升两平，救回 19 个旧断档中的 15 个，丢掉 4 个旧成功格。保留高压有效触发。只看断档数会把丢失高压成功误判为改进。
3. 从重建目录的 `dev_pairs.csv` 过滤 policy=BR、ref=old、safe_delta<0。纯治疗退化为同级 M 的 --H、-H-，低十级 guard 的 --H、plain 与 shield 的 H--、M 的 -H- 和 H--，以及同级 shield 的 H-H。另检查混搭退化。用生成的 `dev.csv` 回放完整曲线。
4. [未见参数汇总](docs/numeric-research/round14/raw/hold_summary.csv)中，第二名治疗在 864 对里新增 32 次全员完成，共同成功中位慢 3.1 秒。第三名在 432 对中没有新增全员完成，中位慢 2.7 秒。它在更高压力的开发曲线仍有价值，不能据此删除。原 12 个世界反复用于不同组合，配对数不能当作独立样本量。

### 指标和停止条件

- `grid` 从 0 到 40 每 0.25 一格。C 全员击杀，D 减员击杀，L 未击杀。safe 是从零连续成功到的最后一格，top 仅记录最高成功点。不可用二分法假设单调。报告新救回格、丢失格、全败、首死时刻、实际治疗费和承伤，保留早退或被上限截断的情况。
- `route` 要求三场都 C，`completion` 允许 D。0 为不可行，不能当成最快。先统计新增成功和倒退，再在共同成功上比较净用时。ordinary 是同队去 H，old 是 AF，drop0/1/2 是撤掉一名治疗者，汇总为 add。nine 和其他组重叠，不可求和。
- R12 的 6912001–6912024、6922001–6922024，R13 的 7013001–7013012 和 R14 的 7140001–7140012 已经看过。R15 可把它们当历史回归，另登记未用样本和停止规则，锁定后再开封。参数世界、队伍和重复压力格分别统计。小型诊断不能代替关键格 256 配对的正式验证。
- 下一轮可先比较固定攻击和固定保命意图，再试只读当刻可见信息的选择规则。全知未来分支只能用于离线估计上界。不能偷看随机流、未来击杀或用重跑结果替玩家做决定。可接受的生存与速度取舍尚无用户定值，提前写清判断依据。若任一硬门失败，报告失败和最小反例，按登记上限停止。
- 交付新轮 PLAN、实现、测试、种子清单、生成脚本、结果摘要、关键反例与 REPORT。逐战表、账本和大文件留在本地，提交前排除生成目录，不上传数据附件。注明哪些属于独立诊断，哪些仍未测。动作稳定后再做职业、合法装备重选与获取成本，先短线后长线；生产一致性和真人试玩须另验。

## 4　发布说明

本仓是独立研究副本。为清除大文件，精简版从新根提交开始。旧克隆宜另存个人改动后重新克隆，避免合并旧历史。公开前将 R6 审稿的本机链接改成相对链接或源码路径文字，去掉两份报错日志中的本机目录，按依赖更新 51 份校验清单。[变更清单](publication-changes.json)列出原始与公开摘要。原模型、算法及研究结论保留。201 份可生成文件仅存[相对路径与内容摘要](tools/generated.json)。哈希可以检查当前字节一致性，不能证明事前锁定时间。R7 历史数据附件已移除，使用[本地重建入口](REPRODUCE.md)。
