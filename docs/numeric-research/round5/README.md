# round5（数值研究，不改生产）
先读 METHODOLOGY.md、REPORT.md 和 gates.json、qd-gates.json。引用来源为原始学术/官方技术文档与开源代码；无第三方代码复制，全部实验为独立Python标准库实现。运行前复制目录，以免覆盖证据。
- python3 -B response.py：开发响应、锁定转换参数，独立响应；首次失败的负域测试原因已修正，代码现使用正确合法域。
- python3 -B summarize.py：中心差分分位、等预算替代响应。
- python3 -B cadence.py：时钟单独结构实验（默认旧，引擎可选新）。
- python3 -B qd.py：固定合法构筑的质量多样性档案。
- python3 -B upgrades.py：8小时共同预算操作对照。
- python3 -B stress.py：独立结构压力诊断，非用于开发调参。
- python3 -B pressure.py：主留出结果失败后，另冻结公共压力梯度和新种子的3,072场边际诊断，不用于拟合。
