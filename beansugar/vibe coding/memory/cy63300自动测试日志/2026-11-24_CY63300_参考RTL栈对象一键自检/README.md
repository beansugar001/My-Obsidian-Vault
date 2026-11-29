# 参考 RTL 一键自检

在此目录运行：

```powershell
python .\run_selftest.py
```

使用本工程已安装的 xPack RISC-V GCC 和 Icarus Verilog，路径沿用上一级的 `build_offline.py`。RTL 需与已审查的提交 `189fff578a44b61a328af08e32e60ac890b19a91` 一致。

每次运行重新编译参考固件和测试台，在 `runs/<时间戳>/` 保存：

- `summary.md`：可直接阅读的结果表。
- `result.json`：源码与镜像哈希、CPU 读回、PLM 内部状态和独立 SRAM 提交记录。
- `ab/ab.log`：A/B 登记与清理的八次存储更新以及 CPU 读回。
- `positive/checked.log`：指针关联、标签和合法写入的独立存储证据。
- `positive/hidden.log` 与 `positive/no_commit.log`：同样读回零时，两种不同的片内状态。固件在两种情况下均保持检查关闭并跳过第二次写入。

四项断言全部通过时返回 0。仿真失败时保留已完成的日志和失败摘要。探针读的是仿真层次内的实际数组。用于 FPGA 时，需要把等价信号接到原型的可观测端口再综合。样片结论单列。
