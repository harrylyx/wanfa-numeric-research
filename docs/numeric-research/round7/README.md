# R7 研究入口

**三次候选均未通过。** 请先看 [验收报告](REPORT.md)、[修复与证据](REPORT.md#二逐项修复对照)、[方法](METHODOLOGY.md) 和 [逐门判定](gate-summary.csv)。根目录为 01，v2 为 02，v3 为 03。v3/strict 只修复发现的根事件上限，不能当作通过的第四版。v3/recovery.py 为独立容量恢复扩展。

## 原地只读核验

使用 Python 3.12 标准库，保留 assert，不用 -O。从项目根运行，测试仅使用内存或临时目录。

```sh
cd docs/numeric-research/round7
shasum -a 256 -c reproducibility.sha256
for d in . v2 v3; do
  (cd "$d" && python3 -B regression.py) || exit 1
done
(cd v3 && python3 -B edges.py && python3 -B acceptance.py && python3 -B verify_strict.py)
```

## 复算结果

以下在研究目录的独立副本内运行，避免覆盖历史输出。保留上级 round6 和 CODEX_REVIEW_R6.md 的相对位置。audit 逐事件核对，summarize 从原始战斗 CSV 核实样本和种子、读取配对差表并按锁定门槛重新汇总，不再执行长线模拟。

```sh
for d in . v2 v3; do python3 -B audit.py "$d" || exit 1; done
python3 -B summarize.py
```

如需从头重演，在另一副本中按 01、02、03 顺序运行，先确认开发选值与原锁一致，再执行开封部分。下列命令会重写副本中的输出。并发输出次序、测试耗时、gzip 时间头可不同，复算应比较解压数据、候选、快照 head 与统计表。

```sh
set -e
for d in . v2 v3; do
  (cd "$d"
   python3 -B develop.py
   shasum -a 256 -c holdout-lock.sha256
   python3 -B regression.py >raw/p0.log 2>&1
   python3 -B experiments.py >raw/tests.log
   python3 -B economy.py >raw/economy.log)
  python3 -B audit.py "$d"
done
(cd v3
 python3 -B edges.py >raw/edges.log 2>&1
 python3 -B edges.py --transfer
 python3 -B acceptance.py >raw/acceptance.log 2>&1
 python3 -B confirmation.py
 python3 -B paths.py
 python3 -B two.py
 python3 -B strict_check.py
 python3 -B verify_strict.py >raw/strict-tests.log 2>&1)
python3 -B summarize.py
```

02 漏计的独立复核使用 v2 中的 fight(team('361'),'rot2',1241001,1.6,CFG,trace=events)，检查受击或反击地址 [60003072,60004096)，见 [事件](v2/raw/child-counterexample.json)。03 的严格对照由 strict_check.py 自动生成。

## 数据字典

- 各版的 PLAN、gates、候选、各阶段 sha256 为登记和锁定证据。development.json 保留落选参数。原始逐战数据在各版 raw/*.csv.gz。pressure-cells、mechanism-cells、dependency-cells、*-deltas、ordered-screen、qd-builds、qd.json、sensitivity.csv 对应各分组。gates-results.json 附样本量、峰值和判定，peak 取原引擎所报，另以独立反例判根预算。
- 各版 raw/策略-种子.jsonl.gz 是逐交易账本，初始装备由构造器恢复。同名 JSON 有 first、rows、audit、余额和阵容，-7d 为中间检查点。ledger-check.csv 给出逐路径核对。economy-snapshots.csv、economy-first.csv、resources.csv、upgrade-audits.csv、useful-waits.csv 跨版汇总。
- v3/transfer.csv、confirmation.csv、push-check.csv、push-*.csv、path-items.json、path-check.csv、two.csv、strict/effect.csv 分别保留迁移、冠军复测、回刷、真实装备、严格两件和限流证据。额外计划、配对区间和失败样本均随目录保留。空结果和删失解释见方法。
