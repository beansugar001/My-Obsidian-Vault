# CY63300 正常 ECALL 异常入口与返回实物结果

2026-11-24。结论 `PASS_ECALL_ENTRY_RECORD_AND_MRET`。普通 SRAM 对照通过，同一次暂停的两份 64 字节邮箱逐字节相同。

| 观测 | 实物 |
| --- | --- |
| ECALL 触发点 | `0x001000A4`，与触发前的 AUIPC 锚点加固定指令长度一致 |
| 异常处理入口 | `0x001000D0`，与 mtvec 写入后读回一致 |
| mcause | `0x0000000B` |
| 处理程序内两次 CPU 自读 mepc | 均为 `0x001000A4`，指向 ECALL |
| mret 前 mepc、返回后 CPU 记录的地址 | 均为 `0x001000A8` |
| 完成标记 | `0x45434131` |

诊断由首个 512 字节启动页加载。反汇编的触发点、返回点和异常入口偏移分别为 `0xA4`、`0xA8` 和 `0xD0`。实物三处执行地址和这三个偏移共同相差 `0x00100000`。初版主机判定直接使用链接地址，误报不一致。保留了初判和原始邮箱，修正后的分析用三处相同的运行基址、独立的 PC 锚点、两次 mepc 读回及最终标记判定，无需重烧。实际映射来源未用本试验确定。

参考 RTL 也通过，使用从零开始的执行地址。旧镜像的 `mepc=0x12C` 偏差不由本轮结果解释。本轮仅验收正常异常入口、记录和返回。启动参数、启动镜像及异常向量完整性保护未测试。

启动命令报告需重连，重连后完成采样。随后恢复 V2C，完整 65,536 字节与原备份逐字节一致，SHA-256 为 `08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a`；两次普通调用返回检查均通过。

证据：[按运行地址复核](board_trial/result_runtime_addresses.json)、[保留的初判](board_trial/result.json)、[OpenOCD 采样日志](board_trial/capture/openocd.log)、[参考仿真](simulation.log)、[恢复验证](board_trial/restore/result.json)。
