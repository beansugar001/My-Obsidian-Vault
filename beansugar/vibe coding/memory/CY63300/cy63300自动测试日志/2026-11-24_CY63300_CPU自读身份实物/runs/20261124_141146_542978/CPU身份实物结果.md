# CY63300 CPU 自读身份的实物对照

日期 2026-11-24。用已审查的 448 字节诊断程序替换首个 512 字节启动页，启动前独立核对 64 KiB。诊断程序自主执行；CPU 直接读取五项标准 CSR，主机只从 SRAM 邮箱取结果。该诊断不访问 PLM、BNB 或检查控制位。

| 项目 | 第一组 CPU 自读 | 第二组 CPU 自读 |
| --- | --- | --- |
| `mvendorid` | `0x00000000` | `0x00000000` |
| `marchid` | `0x00000000` | `0x00000000` |
| `mimpid` | `0x00000000` | `0x00000000` |
| `mhartid` | `0x00000000` | `0x00000000` |
| `misa` | `0x00000000` | `0x00000000` |

两组普通寄存器对照值不同，五项 CPU 读数均未跟随这些值变化。普通 SRAM 的两组读回 `0x1357ABCD / 0x2468BCDE` 正常，结束标记为 `0x43494431`，两份暂停期邮箱原始数据一致，无固件记录的异常。参考 RTL 仿真也读零，不能据此建立流片版本对应关系。

诊断启动后需要重新连接 OpenOCD。重连时 OpenOCD 横幅读到 `misa=0x201`，恰好与诊断固件第二组设置的 `ra` 对照值相同，而同次启动的 CPU 两笔 `misa` 读数均为零。这支持此前标准 CSR 请求可能取到普通寄存器的诊断结论。不能把横幅读数当作有效的 ISA 或版本数据。

原始证据：[仿真](simulation.log)、[板端邮箱解析](board_trial/result.json)、[采集日志](board_trial/capture/openocd.log)、[板端反汇编](board.disasm.log)。

已恢复 V2C。完整 65,536 字节与本轮备份逐字节一致，SHA-256 为 `08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a`。两次独立连接均核实 `ra_matches=1`、`leaf_calls=1`、`saved_ra=0xE8`。[恢复验证](board_trial/restore/result.json)。
