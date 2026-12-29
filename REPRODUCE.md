# 从精简仓库复现数值研究

仅需克隆本仓，无需下载任何 Release 附件、生产游戏、存档或相邻目录。建议 Python 3.12（标准库，保留断言），完整 R10–R14 另需可用的 C++17 编译器（macOS clang++）。先读 [交接文档](HANDOFF.md)、[方法论](docs/numeric-research/METHODOLOGY.md) 和对应 `PLAN.md`、配置文件、锁定清单；随机种子在各轮脚本及预登记文件内，勿改动后声称复现旧结果。

## 接手 R15（推荐）

```sh
python3 -B tools/check_handoff.py --replay
python3 -B tools/rebuild.py 14 --out rebuilt/r14
```

第一条检查保留文件的摘要、5 项 R14 单测、汇总与关键反例，并在临时目录重新生成 R14 的八份结果，验证其中四份移除的原始表摘要及 21 个反例。第二条把相同的研究目录结构留在新建的 `rebuilt/r14/docs/numeric-research/`，用于逐战排查。既有输出目录不会被覆盖。无需先重跑历史研究。

## 重建其他阶段

|命令（仓库根目录执行）|范围|
|---|---|
|`python3 -B tools/rebuild.py current --out rebuilt/current`|R10–R14，按固定依赖顺序重建|
|`python3 -B tools/rebuild.py 9 --out rebuilt/r9`|R9 独立重建，先生成所需 R6 回归夹具|
|`python3 -B tools/rebuild.py 8 --out rebuilt/r8`|R8 历史入口|
|`python3 -B tools/rebuild.py 7 --out rebuilt/r7`|R7 历史入口|
|`python3 -B tools/rebuild.py early --out rebuilt/early`|R1–R6 历史入口|
|`python3 -B tools/rebuild.py fixtures --out rebuilt/fixtures`|两张 R6 回归夹具|
|`python3 -B tools/rebuild.py all --out rebuilt/all`|全部阶段入口；长线模拟耗时可能很长|

不指定 `--out` 则使用临时目录。历史入口按 [tools/history.py](tools/history.py) 调用；逐行结果与原始摘要比对。R7–R8 的完整经济长线、早期至 R6 的完整重建和 `all` 尚未完成独立端到端验收；接手时先用已验的 R14、current 或 9，历史入口有任何失败须保留原证据并修复生成流程，不能捏造结果。

## 如何核验

- [tools/generated.json](tools/generated.json) 记录省略文件的 SHA-256；gzip 数据比较解压字节，避免时间头造成误判。
- 每轮原 `reproducibility.sha256` 保留用于审计。精简源目录原始表有意缺失，不应直接对其执行完整校验，应通过上述重建入口。
- R14 的回归案例另见 [tools/r15-cases.csv](tools/r15-cases.csv)。不要用回归通过代替正式留出通过；目前整体数值仍未收敛。
- 重建目录已被 Git 忽略。下一轮提交仅保留脚本、预登记、种子、参数、结果摘要、关键反例和报告；勿提交完整逐战表或压缩附件。
