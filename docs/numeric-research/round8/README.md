# R8 研究入口

**未通过冻结。** [结论与诊断](REPORT.md) · [原始方案](PLAN.md) · [经济试验](economic-plan.md) · [开封补充](protocol.md) · [验收判定](results.csv) · [样本清单](samples.csv)

## 复现

Python 3.12 标准库，保留断言。R7 未修改，R6 两个旧 CSV 仅用于反例。只读核验从项目根执行。

```sh
cd docs/numeric-research/round8
shasum -a 256 -c reproducibility.sha256
python3 -B -m unittest -v regression edges acceptance hard transactions
```

以下命令在独立副本执行，保持相对路径。已有结果会被覆盖。只做复算可直接运行最后两条，verify 需要已生成的原始试验、tests 日志和检查点。禁止将已见数据视为新留出。

```sh
set -e
cp initial.json candidate.json
shasum -a 256 -c development-lock.sha256
python3 -B experiments.py dev
shasum -a 256 -c candidate-lock.sha256
python3 -B allocation.py
shasum -a 256 -c holdout-lock.sha256
python3 -B -m unittest -v regression edges acceptance hard transactions >raw/final-tests.log 2>&1
python3 -B experiments.py holdout
python3 -B economy.py
python3 -B auto.py
python3 -B isolation.py roles
python3 -B isolation.py winners
python3 -B isolation.py owned
python3 -B tree_check.py
python3 -B diagnosis.py
python3 -B verify.py
```

完整性清单用于原件。重新运行的日志、压缩时间头和并发顺序可变，比较解压行、快照 head 和结果表。程序成功返回表示完成检查，冻结与否应读 results.csv 的 FAIL 及 MISSING。initial.json 只在开发前提供统一敌人系数，候选由脚本按固定损失生成。预注册、开发、选值、经济及隔离分别见 prereg、development-lock、candidate-lock、holdout-lock、isolation 的 sha256。清单只能证明文件一致，无法独立证明外部时间。

## 样本与统计

- 2100001 起 12 对，S/T/W 条件开发。2110001 起 256 对，开发库存篮子。2200001 起 256 对，主挑战、属性、机制。2210001–2210004 为有序阵容筛查，2220001 起 8 对为档案筛查，2230001、2231001 起 256 对为隔离与可行性。2240001 为十条主经济路径，2240002 为两条七日。2250001、2260001、2270001 起各 256 对为角色、实装、胜者复核。2310001 起 2058 条事件检查只查正确性。原 67001–67004 为回刷反例。2121111 为一日接口检查，排除于总样本。
- 角色 0–6 对应剑、雷、毒、体、召、医、阵。每个角色六件。主格同级 Lv30 精良，公共防御开、无宠。单槽换同级白装，T1/T3/T5 都用实际生成器的词阶倍率和 0.95 掷值，同一格两臂点数相同。T3 为主判。机制四件穿在第一人，主、次场共用阵容，救援策略开，on/mute/refund 分别指激活、禁用保留预算扣点、停用返还至合法散件。主场、次场及对照固定于 experiments.py 的 tests、MECH。其他槽不变。
- 胜数/时 = 3600 × 胜数 / 全部尝试及每场 3 秒恢复总秒数。HP 为全队生命比例时间积分均值，alive 为存活时间比例。每格 Wilson 95%，压力和结构差先按同种子聚合再计算正态近似区间。配对差使用同种子差及效率比一阶影响函数，零胜对照相对值留空，极少胜时只解释胜率。全胜时零方差不保证外推。属性、机制、角色、实装三臂比较分别使用 Bonferroni 297、120、1704、288 项。正收益要求点门及校正下界大于零，代价只判点估计。补充对照及交易的区间只作诊断，未对所有后验分析联合校正。
- QD 全枚举 20 有序不同代号 × 3 节点 × 4 配置，前两人同档，按所有阵容的实际战斗向量去重。混合与仅 1.6 按平均胜率 ≥50% 入档，分箱为 HP、每秒有效治疗、每秒衍生计数。procs 是职业与技能衍生的行为描述，事件树另计。不同节点档位的装备品质不同。每上下文按胜数/时并列分票，全败无票。禁机制在原候选内重选。角色可行门为指定队类至少一格达到 60%，不能解释为普遍可行。
- 经济代理访问末前 120 秒等待战斗与休整结束，预览、审计使用与实战分域的种子。审计采用下一层，至少一项达到 3% 效率或 3 个百分点 HP 或胜率，且升级后有胜场、胜率不降、效率下降不超 10%。对照零胜时效率差按零处理，靠绝对量。材料、访问可执行、实际使用和审计通过分列。空白为未观测或无该操作，右删失到路径末。多次交易不等于独立玩家。低运下调普通掉率与高品权重 25%，未校准为真实分位。

## 文件与限制

- model.py、battle.py、journey.py 为同源规则，flow.py 运行时逐事件复算余额、首通、时间、掉落 UID 与摘要，核对每个快照。完整规则哈希绑定脚本和配置。普通属性兑换在 model.py，敌方压力、易伤、阵法、暴击、持续与召唤动作在 battle.py，定向计数、价格与事务在 journey.py。
- raw/*.csv.gz 保存试验逐场行。raw/策略-种子.json 有收入、消耗、首达、支付审计、拒绝、分段摘要、首穿及七日实装。对应 jsonl.gz 保存所有非 repeat 事件及每 4096 序号记录。普通回刷的其余逐笔数据未永久保存，离线重新独立验证整链需用原种子重演。日七 reload 检查点另存 -7d.json。XP 按升级后净余额入账，毛收入无法从余额单独恢复。
- tree-check.csv 保存每个树的摘要及上限，六个 trace-*.json 给出样例。event 字段为时间、标识、序号、同根父序号、定时来源、类型、作用方。即时子动作不能递归，定时脉冲从来源追溯。时间线中的 state、hit、taken 等为观测记录，不重复计事件。
- 汇总由 verify.py 和 diagnosis.py 输出。战斗开发与正式留出不共享随机段，角色组成有意匹配。W 不代表生产候选。研究结果未验证永久存储容量、生产客户端或真人体验。
