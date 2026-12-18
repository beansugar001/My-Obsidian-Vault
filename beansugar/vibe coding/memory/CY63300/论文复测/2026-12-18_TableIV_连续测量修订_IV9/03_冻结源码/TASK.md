# Table IV｜指令级延迟测试包任务书

制包 Codex：在 `00_修复与打包.md` 的冻结版本和交付规范下，生成独立 IV 包。先审计历史 Table IV 20 轮、W8 的 16016 笔原始记录及作者 `microbench/instruction_latency.c`，检查是否为实际硬件操作、是否含占位实现。复用已核实工具，不能把历史数据当新结果。附上足够的源码、输入、构建及仿真入口。执行同学只需解压到短英文路径，按 README 运行 CHECK、SMOKE、RUN、COLLECT。全程离线，不上板。

## 正式任务

依据论文第 9、10 页。输出列固定为 `Operation / Scenario, BASE, SEHTAG, Extra, Sec. stalls`，单位 cyc/op。按下列 10 行保持顺序：

1. halloc / free-pool
2. halloc / quarantine reuse
3. halloc / HAT near-full
4. hfree / normal
5. hfree / double-free
6. LDMeta / hit
7. LDMeta / miss
8. Checked load/store / hit
9. Checked load/store / miss
10. Bounds/UAF detection

第 5、6、7、10 行 BASE 与 Extra 为 N/A。异常类仅核对经授权的已有防御性回归证据，缺少合格记录则标未验证，不生成额外攻击程序。其余行缺数不得填写 0。未测、失败和不适用分开表示。

- 每项每轮预热 1,000 次，之后计量 100,000 次操作，重复 20 轮，计量期间禁用 UART。区分实际执行操作数、循环次数和预热数。发布前固定场景、工作集、分配布局、状态复位、随机序列及依据，保留全部轮次。未确认条件标为重建，不为减少误差切换实现。
- 每个有效模式按同条件测空循环，检查反汇编确认循环未被优化掉。每轮 `cyc/op=(计量总周期-匹配空循环周期)/实际计量操作数`；同场景、同轮配对后 `Extra=SEHTAG-BASE`。负值保留并标疑点。不能直接把 EX 拍数或总耗时替换该值。
- `Sec. stalls` 必须独立计数。提供信号到定义的映射、重叠停顿去重、边界波形和分母，不能用 Extra、单独 freeze 或目标值反推。没有证据时只报本地代理指标。核对命中/未命中计数和预期状态；若读写分开测，保留分项并说明合并依据。
- 论文提及 XSim 和 Verilator。注明实际仿真器版本，Icarus 作为兼容对照单列。区分 RTL、FPGA 执行和样片，缺实物数据不代填。SMOKE 至少验证正常分配、空循环、命中/未命中标志及统计链路，缩短规模必须标 `smoke`。

## 验收和回传

输出 `rounds.csv`（版本、场景、模式、轮次、输入标识、预热、N、原始周期、空循环、独立停顿、命中/未命中、正确性、日志路径）、`table_IV.csv`、`coverage.csv`、关键波形和异常清单。每项报告有效轮数、逐轮结果、均值和标准差。缺轮或失败不能静默剔除；不足正式规模不得称为完整复现。每种条件提供可复算的样例行。回传 COLLECT 生成的压缩包，不只交截图。
