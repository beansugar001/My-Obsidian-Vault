# CY63300 SEHTAG GitHub 原版 RTL 仿真

测试日期 2026-11-18。RTL 来源为 Chip-Security-Lab/Repo_Fanglongrui，提交 189fff578a44b61a328af08e32e60ac890b19a91，运行前 Git 工作树干净。本次使用原版源码编译，测试台只提供时钟、指令 ROM 和普通内存模型，并观察内部信号。GitHub 提交与流片版本的对应关系仍待版本记录确认。

| 检查 | 结果 | 仿真证据 |
| --- | --- | --- |
| 合法 32 字节对象分配 | PASS | 原版独立模块返回 0x20000000、tag=1，对象元数据 freed=0、generation=1。 |
| 分配后对象内读写 | 模块对照 PASS | 测试台用分配地址写入并读回 0x1234abcd。此步骤是测试台访问模型 RAM。 |
| 原版 CPU 普通存取 | PASS | 使能安全检查前，CPU 各完成一次普通读写，读回 0x1234abcd。 |
| 原版 CPU 发起合法对象分配 | FAIL | 安全检查使能时，执行级看到仓库模块夹具使用的分配测试字一次。HAT 请求和返回各为零，目标寄存器为零。CPU 对受保护对象的读写未到达。 |
| 仓库原生微基准编译 | BLOCKED | 本机 RV32IM 工具链拒绝 halloc 和 hfree。仅做了编译检查。 |
| 实物验证准入 | BLOCKED | 原版 CPU 端到端链路未通过。本轮仅执行离线仿真。 |

## 原因和证据范围

- 仓库 rtl/tb/mcu_security_testbench.v 第 115–125 行以独立端口提供尺寸和标签，同时注入分配指令。CPU 对照将同一指令字 0x0000108b 作为派发刺激。独立端口数据只在模块夹具中提供，本次未据此推定完整的 CPU 指令 ABI。
- rtl/core/tinyriscv.v 第 1244 行将 HAT 的 enable 接到 hat_enable，第 1272–1276 行把该请求的使能和参数接成常量，当前 CPU 顶层没有开放这条 HAT 分配请求路径。CSR 安全检查使能能置位，指针查询路径也另有接线。
- 源码的常量连接可解释原版 CPU 测得 HAT 请求为零。对这条路径扫更多合法输入不会改变请求使能。要验证流片上的原生行为，应取得匹配的 CPU/SoC 集成版本、原生分配指令定义和工具链，再通过 CPU 分配、返回指针、合法对象内读写的端到端仿真。
- 本次 CPU 测试只覆盖 CPU 顶层及其已实例化模块，指令与数据由测试台供给。未从 SoC Flash 启动，未接触实物。

## 复现与产物

在本目录执行 .\run_stock.ps1 -Repo <GitHub 仓库绝对路径>。本次退出码为 1，来自 CPU 分配准入检查失败。commands.json 和 module/commands.json 记录编译及仿真命令。module/run.log、cpu_run.log 和 native_toolchain.log 为原始结果。两个 VCD 分别保存模块及原版 CPU 对照波形。SHA256.csv 保存仿真脚本、输入、原始日志和波形摘要；rtl_source_sha256.csv 保存关键原版 RTL 和原生头文件摘要。
