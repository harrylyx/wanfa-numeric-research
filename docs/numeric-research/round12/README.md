# 复核 R12

在本目录使用 Python 3、C++ 编译器和相邻的原版 round10、round11 目录。保持 Python 断言开启。

```sh
shasum -a 256 -c reproducibility.sha256
python3 -B capacity/verify.py
python3 -B capacity/trade.py
python3 -B reproduce.py
```

最后一条在临时目录从计价、枚举、开发门、反例、单测到固定参数回放重建全部原表并比对字节。直接运行各阶段生成脚本会写入对应的 raw，日常复核请用上述入口。根目录是均分初版，capacity 是唯一重构，correction 保存 450 甲不成立假设的原代码和错误。各阶段 sha256 记录本地内容锁，无法单独证明时间先后或第三方盲测。日志运行时长不作重建字节要求。

[实验登记](PLAN.md) · [报告](REPORT.md) · [重构登记](capacity/REVISION.md)
