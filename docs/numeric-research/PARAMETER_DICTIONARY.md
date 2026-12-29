# 参数字典与可拟合范围（候选）
parameters.json 是研究参数版本 candidate-0.1，非生产配置。数字没有来自同行评审的“最佳值”。待验证的上下界为参数搜索建议；硬合法域优先。

| JSON路径/变量 | 单位和初始值 | 取值约束、用途和搜索建议 |
|---|---|---|
| scaling.log_linear/log_curvature/knee | 每等级log .028 / .75 / 30级 | 非负/正整数；建议 a=.015–.045、b=.3–1、k=15–50，在真实长线目标后拟合 |
| combat.tick_s / timeout_s / rest_s | .25 / 75 / 3 秒 | tick>0、timeout>0、rest>=0；候选固定tick，后续事件驱动跨引擎比对 |
| combat.armor_k / rating_k | 45 / 22，归一评分 | 正数；30–60与15–40建议，统一尺度不随表意误变 |
| combat.mitigation_max / resist_max | .8/.7 比例 | [0,1)，抗性独立，调整敌人档而非角色作弊 |
| combat.variance / crit_base / crit_extra | .08/.08/.65 比例 | variance∈[0,.5]；pcrit∈[0,1]；e≥0且设上限 |
| combat.crit_rate_cap / crit_extra_cap / haste_cap / pen_cap | .8/1.5/.8/.7 | 百分数上界，严禁超1概率；crit_extra_cap仅规格目前固定crit_extra .65 |
| combat.shield_cap_hp | .5最大HP | [0,1]，避免无限盾 |
| combat.proc_budget_per_root / global_tick_event_cap / dot_stacks_max / summon_max | 3/128/10/2 个 | 正整数，当前候选实际断言；正式事件代际额外检验 |
| combat.action_interval_min | .5秒 | 生产最短回复；当前各角色period/haste周期满足，独立触发调度尚缺 |
| classes[school].atk/hp/armor/resist/period | 各派基础属性和秒 | 正基值；base tuple统一预算待配对拟合，引擎系数见MODEL_SPEC，第5节 |
| gear.slot_budget | 12/12/9/9/9/9 归一评分 | >0，成本币值先确定后校准 |
| gear.quality_mult / affix_count / mechanic_reserve / tier_fraction | 见表，5档 | 单调不降；份额0–1；总花费≤预算，特殊/套装计机会成本；当前脚本已验证随机预算 |
| gear.enhance_gain | .08每级，普通评分 | 非负；长期候选对数化，收益和资源费率一起评估 |
| gear.quality_weights / boss_quality_weights | 五档概率 | 每项[0,1]且各池总和1；不同区域等级可另版本化；普通实际样本20,000 |
| gear.drop_probability / boss_every | .62 / 5层 | 概率0–1、周期正整数；纯概率研究普通单件，生产首领独立奖/额外掉落待实现 |
| gear.reforge_cost_essence/stone; craft_cost_iron/stone | 18/24、12/36 个 | 正整数；前者为规格占位，后者为低级例子/基线经济，稳定单位宏观另见normalized_craft；正式确立唯一成本表 |
| gear.salvage_iron / salvage_essence | 5档整数 | 资源非负、交易闭环校验。打造后分解不允许净生成可回购资源 |
| gacha.{companion,pet}.{base,soft_start,slope,hard,featured} | 概率、连续失败数、增加比例、抽数、目标概率 | p(n)单调非降且最后1，soft<hard−1；两个池独立；精确递推已经验证 |
| gacha.{companion,pet}.daily_income | 5/3 抽/有效日 | 仅示意固定收入用于目标日期分布，真实收入由首通与会话生产分布确定 |
| economy.offline_cap_h / initial_* | 8 小时/材料数量 | 非负整数初始额度；0收益暂停、存档幂等正式待测 |
| economy.stone_per_win/iron_per_win/essence_per_win/xp_per_win | 5/2/1/6 单位/胜 | 资源守恒实际模型，胜败都消耗时间 |
| economy.level_xp_base/level_xp_linear | 55/4 经验 | baseline指数经济参数，仅保留对照；第二版使用normalized_xp |
| economy.reward_growth/cost_growth | .014/.020 每层log | baseline指数经济参数，现不采用；保留失败证据 |
| economy.normalized_reward_exponent/normalized_cost_exponent | .35/.70 | 稳定单位经济增长，非负；真实成本/净收益/结构待拟合 |
| economy.normalized_xp_base/normalized_xp_linear | 90/20经验 | 稳定候选按等级线性成本，实测宏观用 |
| economy.normalized_craft_stone/iron / normalized_craft_limit_per_h | 180/75材料，4次/有效小时 | 宏观代理行为限制、不是正式产品限次；正式真实18槽与锻造品质条件再拟合 |
| economy.enhance_cost_base/growth | 12/(1.28)^h 精魄 | 宏观单序列代理，未真实分配18槽强化。正式按实际收益和等待目标校准 |
| economy.first_clear_stone / first_boss_draw_token | 15石/1券 | 首通唯一，第二版宏观按层差增奖；道侣每5层/灵宠每10层示例，实际奖ID未实现 |
| economy.farm_bench_difficulty | 1.8倍 | 稳态宏观更新率标定，非正式普通层常数 |
| ENEMY_TABLE / difficulty | 每类敌基础hp/atk/armor/resist/period、倍数 | 当前研究数组候选；在开发组先定义目标，0/1失败格保留；攻击/HP/抗性拆分测试，不逐队调参 |
| DEV_SEEDS / SEEDS / 5001..5008 / 6001..6008 | 整数种子集合 | 开发/验证/转移/装备配对分离；正式新增测试种子且不反复拟合 |

建议生产 schema 对每字段注明 active/experimental/deprecated、范围、单位、来源、版本、变更审批和UI说明。当前未形成统一最终系数，尤其 baseline 和 normalized 两套经济参数不得同时被生产消费。
