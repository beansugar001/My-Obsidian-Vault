# 资料清单与证据等级

## 数字设计说明

| 文件 | 版本/范围 | SHA-256 | 用途 |
|---|---|---|---|
| `D:\project\RISCV-63300\数字设计文档.pdf` | A0，147 PDF 页；I²C：PDF 117–120；引脚复用：PDF 145–146；Memory Map：PDF 9、15 | `14D217528EA859D4170A93182DF949D232A4D91860156CDE38669D581224EBCC` | RISC-V 目标寄存器、地址、默认值、I²C pad 能力及总线图 |

要点：I²C 基地址 `0x40002800`，映射在 APB5；SYS_CTL 基地址 `0x40021800`，映射在 AHB3。I²C CLK gate 在 `0x4002180C[5]`，RISC-V 手册的 I²C reset 在 `0x40021810[5]`。Pad8 的 I²C SCL 是 `(io)`，Pad9 SDA 是 `(io)`；其他列作 I²C SCL 的 Pad 为输入 `(i)`，不能作为主机 SCL 输出。引用 PDF 表格时以 PDF 页码而非纸面页码为准。

## ARM 原始参考工程

根目录：`D:\project\63300\63300材料\cod\CY63300_SecureFw_cs_common_chip`

| 文件 | 声明版本 | SHA-256 | 说明 |
|---|---|---|---|
| `DRIVER_LIB\src\cj32l01xx_i2c.c` | 文件头 V1.0，2022-05-09 | `0CB18540CFD2009A65137F86A2C06F94A26B5BE759287F8A91345223A086C379` | MasterInit、模式/阈值/收发 API |
| `DRIVER_LIB\inc\cj32l01xx_i2c.h` | 同工程头文件 | `CE1C031545D7B5F3FCEFE7E996E065B488D51D8FF21FF0E15289BC478E644EF7` | I²C 位定义、结构体 |
| `DRIVER_LIB\src\cj32l01xx_rcc.c` | 同工程 | `F2C5827700B70B2BCC2A54FCDA4FC05B4A5F0D9EF5C0F9B5D52B9EDCB91BA4C8` | PeriCLK_Cmd、Peri_SoftReset |
| `DRIVER_LIB\inc\cj32l01xx_rcc.h` | 同工程 | `9275E8BE8CDECDE365E1CC7F3BA7408AA82672E19EC011DCB43667C767C344DA` | RCC 枚举位 |
| `DEVICE\cj32l01xx.h` | 同工程 | `D2A6DA86393371B75A8001D77D5B3895ABC6602BF2366D05579DD88433193E94` | ARM 外设地址与寄存器结构 |
| `D:\project\63300\CY63300_测试样例\IIC_Master.c` | 配套轮询式 Master 样例 | `50704B5EBF0D9573F8EED23566AE5235B500EFB195C0C19D72E7813F165BD4E7` | PAD8/PAD9、7-bit `0x50`、轮询错误与 STOP |

重要冲突：ARM 驱动 `I2C_PCLK` 是 bit5，和 RISC-V 手册一致；ARM Device 头文件另有 bit2 的过时/冲突宏。ARM RCC 的 I²C reset 是 bit2，但 RISC-V 手册是 bit5。RISC-V 实物以 RISC-V 数字设计说明为准。ARM `I2C_MasterInit()` 不调用软复位。

## RTL 与模型

| 文件 | 类型 | 证据边界 |
|---|---|---|
| `D:\project\RISCV-63300\恢复jtag后\cy63300_v31_i2c\rtl\i2c_behavioral_mmio.v` | 行为级 I²C MMIO 模型；SHA-256 `B004209CBE81B106ECA7A1B7EBBE6890A5BAF550BC88AEA2B493054A5200F7EC` | 可辅助核对软件握手和测试平台行为；不是流片 I²C IP RTL |
| `D:\project\RISCV-63300\恢复jtag后\CY63300_V5.2_SBA_RIB\original\rtl\core\rib.v` | RIB 参考 RTL | 可提出 SBA/RIB 请求提交风险；不证明实物内部实现 |
| `...\original\rtl\debug\jtag_dm.v` | Debug Module 参考 RTL | 仅是当前项目参考快照 |
| `D:\project\RISCV-63300\CY63300_AUTO_TEST\snapshots\rtl_provenance.json` | 来源快照清单 | 表明 V5.2 原版/修改版文件快照与哈希；不是芯片签核网表 |

本轮没有可确认属于真实 CY63300 流片的 I²C IP RTL、综合网表或内部 trace 信号定义。RTL 根因只能标为模型线索。

## 关键真实芯片记录

| 阶段/记录 | 已记录事实 | 证据边界 |
|---|---|---|
| V4.4 `cy_v44_clock_on.log` | IDCODE `0x1E200A6F`；DMSTATUS `0x00430382`；PERI_RST=0、CLK=0、MODULE=2；写一次 `0x4002180C=0x20`；两次读回 `0x20`；阶段成功 | 历史实物记录；证明该阶段该次 gate 写对读路径可见 |
| V4.4 CLK_DIV0 阶段 | 既有报告记录 raw `0x20→0x21` 和独立恢复 | 必须结合同阶段原始日志逐项核验后才引用为强证据 |
| V5.6 系列 | 时钟后 FIFO/MODULE_CTRL 操作出现读回异常 | 每子阶段用原始日志复核，不能只引用摘要 |
| V5.7 `ChangeDiv` | CLK_DIV0 两次回读为 `0x20`，预期 `0x21` 未见；脚本有写后 100 ms 等待 | 不支持单纯“读太早”已被证实 |
| V6.1 只读报告 | PERI_CLKEN=0、PERI_RST=0，各三次一致 | 仅是当时快照，不代表当前值 |
| V7.5 stage 01/02 | IDCODE 正确，但新的会话内 CPU 为 running；未读完整前置寄存器，目标 MMIO 写为 0 | 尚未实际重做延时写入实验 |
| V7.5 halt-only 阶段 | 同会话发 halt 请求后观察到 halted，DMSTATUS `0x00430382` | 只读 halt 成功；新会话再次观察到 running |
| BBX-V76-A | 当前目标探针序列号 `07000001006700343500000a4e57354aa5a5a597969908`；IDCODE正确；同会话 halt 成功；PERI_RST/CLKEN各三读为0；一次SBA写 `PERI_CLKEN=0x20` 后7/163/319/513ms读数仍0；SBCS一直0x20040404 | 实物现场记录；写未对SBA读回可见，不能断言总线内部是否收到 |
| BBX-V76-B | 同一调试身份；RAM `0x20008000` 两次原值稳定`0xD7F5F64F`；SBA写图样`0xA5A55A5A`后仍读旧值；随后按计划请求原值写回并读到同一原值；pattern写+restore共2次SBDATA请求 | 支持通用SBA写在该会话也不可见；但图样从未可见，所以“写回原值”读回相同不能独立证明恢复请求提交 |
| BBX-V77-CPU-STORE-01 | IDCODE正确；同会话halt及DMSTATUS通过；`ABSTRACTCS=0x01000003`、`ABSTRACTAUTO=0`；SBA稳定读到RAM原值；Program Buffer读回为0；依项目中“可能只写”证据，未用该读回作判定；请求CPU `sw x11,0(x10)`，Abstract Command无cmderr、DMSTATUS仍halted，但SBA仍读原值；x10/x11/DPC最终恢复一致，未执行目标MMIO写 | CPU store结果对SBA读回不可见；恢复原值的读回与从未改变时的值相同，不能证明恢复store提交 |
| BBX-V77-CPU-STORE-02 | x7抽象写入`0x12345800`后读回一致；请求Program Buffer `addi x7,x7,1`，AbstractCS无busy/cmderr、DMSTATUS报告halted，但x7仍为`0x12345800`；x7与DPC恢复读回一致；结尾请求写入安全NOP | 当前实测未观察到postexec的GPR效果；未写SRAM/MMIO；参考RTL与此现象相似但不等于流片实现 |

## 上位机快照

2026-11-05 本轮只读进程检查看到 `jtagserver`，未看到 `openocd.exe`，OpenOCD 常用端口无监听结果。该进程名称与 Quartus JTAGServer 历史相符，但本轮没有读取到该进程路径/服务细节，也没有证据证明其占用了 CMSIS-DAP；禁止据此结束它。

## Debug Module 参考 RTL 线索

V5.2 `original/rtl/debug/jtag_dm.v` SHA-256 `F918FD2BF8BD700DC001894951048CFC2D1D2549B5B010D0AD953229E4A3F543`：COMMAND分支位于第233行起，只在第241行 `data[18]==0` 时执行Access Register分支；响应拼接第314行固定带 `OP_SUCC`。因此参考模型对postexec=1没有显示执行动作，却可能答DMI成功。这与本轮postexec无cmderr但x7未变化相似。另在第253–256行，抽象写DPC会置 `dm_reset_req`、清 `dm_halt_req` 并把DMSTATUS切到running模式；本轮CPU-store阶段在DPC恢复写之后，最终DMSTATUS从`0x00430382`变为`0x00430C82`。两者时间关系值得向供应商核对，但参考RTL不是流片芯片根因证明；后续实验禁止再抽象写DPC，除非先有芯片版安全说明。
