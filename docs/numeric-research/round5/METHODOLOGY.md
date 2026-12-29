# 万法归宗数值设计方法论 v0.1
目标不是锻造全局最高DPS构筑，而是在总预算与可解释机制下，产生有不同优劣和成本的可行方案，让刷宝和换装有真实意义。模拟是否好玩、留存能否提升必须由真人行为确认；当前没有玩家数据。以下所有数值皆候选，正式引擎未更改。

## 一、学习证据（原文/代码，不复制）
1. **SimulationCraft** 官方技术文档 [StatsScaling](https://github.com/simulationcraft/simc/wiki/StatsScaling)，页面2025-09-07修订；[仓库](https://github.com/simulationcraft/simc) 当前 midnight 分支，主项目GPL-3.0及其他许可证。阅读了差分、中心差分、DPS/HPS/死亡/承伤指标、smooth_scale_factors独立随机流、reforge_plot_stat固定预算交换图。关键经验：局部边际价格受当前属性与伤害方差影响；只设同seed不能保证配对随机一致。可借方法，不移植游戏数值或代码。当前未成功取得SimC对应C++文件，文档已足够复现方法。
2. **Path of Building Community**，dev分支，[架构说明](https://github.com/PathOfBuildingCommunity/PathOfBuilding/blob/dev/docs/rundown.md)、[CalcTools.lua](https://github.com/PathOfBuildingCommunity/PathOfBuilding/blob/dev/src/Modules/CalcTools.lua) 源码、[LICENSE.md](https://github.com/PathOfBuildingCommunity/PathOfBuilding/blob/dev/LICENSE.md) 核心MIT（另列第三方组件许可）。具体读 calcLib.mod/mods/val、doesTypeExpressionMatch、canGrantedEffectSupportActiveSkill：计算分层和技能标签可把装备效果适用性、基础值及不同叠加族解释开。对万法的启发是稳定ID+来源+条件+作用对象+叠加规则+时间点，不把所有百分比塞进一个战力。借数据结构概念，不复制PoE内容、模型数值、资源。
3. Rupp & Eckert, IEEE CEC 2024, [GEEvo原文](https://arxiv.org/html/2404.18574v1) §III 与V，配套[MIT源码](https://github.com/FlorianRupp/GEEvo-game-economies/blob/master/geevo/nodes.py) master。实际阅读Source.step、Pool.consume/step、Converter.consume、RandomGate.consume、Drain.consume：资源从来源经随机分流进入存量再经有成本转换；先校验可用，再扣输入并发输出；循环有防护。作者明确库存相关动态边、策略反馈与真人测试仍不足，本游戏必须补可选择行为、非固定库存回馈、负账不变量，不能照抄论文的全量最优。
4. Mouret & Clune (2015), [Illuminating search spaces by mapping elites §3/9.4](https://arxiv.org/html/1504.04909v1)；[pyribs GridArchive文档 v0.12.2](https://docs.pyribs.org/en/stable/api/ribs.archives.GridArchive.html)及[GridArchive.add源码 master](https://github.com/icaros-usc/pyribs/blob/master/ribs/archives/_grid_archive.py)。阅读档案按行为描述符归格、有质量门槛且同格取最优、覆盖和质量可分开测、非有限输入检查。该算法并非RPG玩法实证；网格阈值必须是设计先注册，不为报好数字调整。本轮候选仅枚举+MAP-Elites式格档案，不声称实现了完整进化MAP-Elites；不需要额外依赖。
5. **Trimps** master [main.js](https://raw.githubusercontent.com/Trimps/Trimps.github.io/master/main.js)，代码头GPLv3+。已读save中导出状态时移除静态怪物/技能/装备成本配置，以及offlineProgress实际重用gameLoop(true)批处理并逐tick记录进度、根据耗时控制每批工作量，finish恢复UI并处理剩余未执行时长。启发：时间游标必须持久、存档与规则版本解耦、离线和在线同源模拟，避免超时吞奖励；不复制GPL代码、内容或曲线，具体其升级价格函数本轮未成功定位。
6. 此前阅读的 Dormans/Machinations、Dungeons & Replicants II、Volz et al、Jaffe等见上级 references.md。论文支持机制设计方法，不支持我们选择的具体数值。

## 二、数值本体与数学单位先明确
- 角色等级L、装备等级l、套装/品质/强化/星级分开。原始评分点 b_j 由合法槽、质量预算分配；属性点 r_j=base_j+sum(intrinsic_affix_points_j×level_relative×enhance×m_j)。m_j 是兑换率，不能反过来修改总预算；基础白值不乘本轮新比率。约束每件基础+词缀名义点总额<=槽位预算×品级倍率×(1−特殊机制预算)，点非负。
- 局部效果：如某评分转为暴击几率、护盾效率、法抗时有上限及凹增益；攻击独立加法、特效泛化事件只读条件，叠加族独立。推荐生产的统一 modifier schema：id/source/version, metric, additive/multiplicative/conversion/event, amount_unit, scope, required_tags, stack_group, cap, duration, priority, triggered_by, internal_cooldown, root_event_id。输出面板带每项贡献、前后差异与适用性；显示“未触发”不伪造增益。
- 未激活属性（如没有任何DoT来源的角色）属于不可适用，不是“零DPS所以提到无穷倍”。普通属性允许跨职业但有标签条件；事件适配跟技能而非职业。
- 时钟和渲染独立。当前每0.5s整点轮询并用 next=t+period，周期实际变成ceil(period/dt)*dt；小幅急速可能全部无效。示例dt=.5，period1.6和1.51都每2s完成；使用next+=period保留相位能逐次产生1.5/2s交替，长期接近理论周期。正式建议按逻辑时间的事件优先队列+确定性同帧排序，行动下限、每源根触发上限、每tick总事件上限；动画FPS只做显示插值。此方案仍改全局节奏，需重新冻结目标并检验全引擎，不能只修一行上线。
- 损失/存活/护盾计算断言有限、单调、无负数、DPS/log尺度；极端跨级仍保留r3主动拒绝保护，不自动通过。

## 三、响应曲线和受约束兑换
先冻结敌型、队伍、成长阶段、种子、三档评分扰动及门槛。保持共享基础压力，不针对某一队伍修改敌人。定义 y=(进度/时间,团队存活时间均值,实际治疗/时间,有效伤害/时间,胜率,死亡/承伤/盾/技能事件)。由于胜率存在阶跃和天花板，进度可测失败（击杀比例/总时间），但不替代真实收益。HP积分与治疗必须区别；治疗量升高可能只是承伤更多。
对相同事件地址随机，每个属性的合法正负扰动：
s_j(h)=[y(b+h e_j)−y(b−h e_j)]/(2h)；
若 b_j−h<0，只允许单边 [y(b+h e_j)−y(b)]/h，不能越界。加点探针同等增量；真正换装时固定总b，比较 b+h e_j−h e_i，每个场景选择同样的共因与起点，转化后实际物理量不相同正是待估计的价格。h=1,3,6 只是候选测试尺度。
对边际函数用多场景响应的分位数，不在单个弱斜率取倒数。预先规范化单位：进度相对变化P；团队HP积分存活绝对变化S；有效治疗相对变化H（非零基线）。本轮仅一个可解释候选：输出目标P；生存1.5S+.25P；治疗.5S+.1H+.25P。目标权重是设计假设，不代表玩家效用。开发集合的正响应比例>=20%、中位正响应>0.0005 才尝试 m_j=clip(sqrt(s_attack/s_j),0.5,3)，attack=1；无足够响应保持原值并打标。正条件中位会偏向有效场景，需保留所有负响应和中心差分分布。本轮转换是有界扰动试验，不是统计显著性或全局最优。
锁定参数/输入后才开留出。要求同预算至少一种适用场景有可见效果（本轮候选3%效率或3pp存活差），普通品质可玩，不能只削攻击降低所有表现。若同一场景胜率和HP已饱和，说明测试缺压力梯度，不能凭天花板断言参数正确；新增压力诊断单列而非悄悄改预注册集。检查转换后是否导致所有角色整体过强、不同构筑集中。数据越过锁定条件则报告失败，结构问题优先，下一轮重新注册。

## 四、构筑质量×多样性
每个构筑固定18槽合法预算、机制预留9/18/24等依据配置、不免费堆新效果；不同选择必须改变行为而非相同数值换名。通用机制A/B/D/E/F是r4现阶段代表池，C/G暂缓。枚举或后续MAP-Elites按胜数/小时质量，选择真实行为描述符如输出速度、平均生存、治疗/秒、持续伤害与触发/秒、交换机会成本。分桶阈值先注册，质量门槛明确，空格不隐藏。统计可行数、覆盖格数/分母、Pareto向量、最佳集中、exp(Shannon entropy)；另记录失败构筑。格内冠军并不代表玩家最喜欢，特别是“最优”排行榜不能等同策略丰富。
对词条机制、基础配套、成型资源分开：机制数量扩展必须增加非支配覆盖；随机池稀释提高目标等待，固定标签概率单独对照；不用重复功能充数量；多队伍、重复职业、换站位、低高阶段，对策可成为局部优势，不追所有队伍均胜。

## 五、资源流和增长、升级价值
源/池/转换/汇用精确事件账本 b(t+1)=b(t)+收入−支出±转移，每事件版本和ID，预先校验余额、物品唯一及输入/输出；定向抽卡/洗练保底递推状态不随保存刷新。非必要升级由玩家选，不按时销毁资源假装平衡。低层过时装/经验自然衰减，高层材料/稀有度更高；每有效时段收益有限，不把战斗速度无限正反馈放大。以目标等待时间P50/P90、可购买有效提升次数、资源缺口、状态饱和和库存复杂度衡量。
同预算比较升级：基于实际资源向量C_j、估计源速率r_j，最短备料时长近似T=max_j(C_j/r_j)，同时持有足额才执行；操作选择基于实际战斗边际改善／T及玩家目标，不将不同资源简单相加；保底尝试次数须含钱不够与换装导致中止的删失。小样本之一先试8h共同预算，独立选强化、继承、定向随机洗练、可选同预算词条交换，全部记录真实付费后结果，不能把0收益交换当有意义消费。若洗练少是无收益，不该靠强制洗练次数调整；先设计明确目标和边际成本。
长期使用同版模拟与存档；区分离线确定性重放与快速经验代理；90天必须包括纯挂机、主动、低运气、不同选择，8h/1d/7d/30d/90d；完整高质量库存安全、分页/批次版本/ID/游标和重复领取。当前r5没有重跑90天/连接正式收件箱，先修结构。

## 六、交付规范
每个实验必须保留可重现配置、输入、版本hash、种子、输出原始行、负结果、报告及是否进入正式候选。工程顺序：不变量/单位→结构式机制→局部斜率/非线性→约束价格拟合→新预算合法构筑→留出验证→经济/稳定性→真人试用。通过前不迁移正式。论文只能作为方法依据，不是玩法、精确数值或留存证据。

### 固定公共压力前沿，避免天花板（新增诊断证据）
同等级应有多个全局共享难度区：普通稳定刷宝，胜率中间的挑战，显著失败但有可改变结果的压力。将敌方共享攻击预算乘统一倍率，敌方HP/机制保持不变；对所有相同场景队伍应用完全相同的梯度，不逐队修改敌人。事先冻结梯度、队伍和新种子，仅判别哪些区域存在边际响应，不调整已锁定的兑换候选。先观察存活积分、死亡数、有效护盾/承伤和治疗、击杀时间；达到团队生存要求以后才以单位时间收益衡量输出。攻击价格仍须对应同一机会成本，不把高压下防御优势推广到低压刷宝。低压可能需要速度，高压可能需要护盾/抗性/回复，有机会成本才会产生真实构筑。详本轮pressure-gates.json与pressure-raw.csv（追加冻结诊断，不属于原拟合留出）。
