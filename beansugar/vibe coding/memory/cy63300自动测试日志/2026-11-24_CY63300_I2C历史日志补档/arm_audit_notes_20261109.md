# ARM I²C 源码复核笔记（2026-11-09）

## 核查范围

- `D:\project\63300\63300材料\cod\CY63300_SecureFw_cs_master`：ARM 驱动分支。
- `D:\project\63300\CY63300_测试样例`：独立的 GPIO/I²C Master/Slave Keil 样例。
- `D:\project\63300\CY63300芯片测试文档.docx`：工程说明及测试记录。
- 当前项目记录：V101/V102 单字节事务与 FIFO 卡住结果。

本轮只做文件审查和测试规划；未连接硬件、未写 MMIO、未启动/复位 CPU。

## 可复核的源码事实

1. 专用 Master 文件 `IIC_Master.c` 将 Pad8/PB2 配 SCL、Pad9/PB3 配 SDA；两脚为开漏、AF3，并设置上拉。文件还把 PAD0/PAD1 配为 AF5 浮空输入，这与 I²C 主线无关，不能因它出现在示例里就带到 RISC-V 配置。
2. 这份 Master 应用配置 `CLK_Div_H/L=1000`、`HOLD=5`、`STOP_MODE=SCL_L`、`ADDR_MODE=ADDR_7bits`，设置地址后才打开 I2C_EN。`cj32l01xx_i2c.c:I2C_MasterInit()` 实际写 DIV 为参数减一，因此目标 DIV0/1 是 `0x3E7`；同时配置 MCTR、HOLD、FIFO enable、MODE=Master。
3. Master 的事务函数每次发送前清 STOP 位和已知 ICR 标志；然后写一个字节到 TX FIFO，在目标 CPU 上连续轮询 SR/RISR/FIFO_SR，并粘住 `WORK_seen`/`DATA_seen`。进入 `DATA_seen && TX_NUM==0` 后发 STOP，再等 WORK 清零。驱动库 `I2C_WrByte()` 只负责 FIFO 空间检查和写 FIFO；`I2C_GenerateStop()` 只置 STOP 位，不等待完成。
4. ARM 示例的对端地址是 `0x50`，配套 Slave 同为 `0x50`，并收集接收计数；它不是 SSD1306 OLED。OLED 当前测试地址 `0x3C` 与 ARM 回环地址不同。
5. I²C 驱动库较早的 `I2C_Master_FS_Routine()` 是另一个版本：它将 GPIOA0/1 配 AF2、`ADDR_MODE=10-bit`，却把 `0x354` 注释成 7-bit，存在自相矛盾。不要拿这段旧例程与当前 Master 应用混用。

## 版本/构建证据缺口

- `Chip.uvprojx`：`main.c` 与 `IIC_Master.c` 的 `IncludeInBuild=0`，`IIC_Slave.c=1`。
- `Chip.build_log.htm` 显示编译 `IIC_Slave.c`；`Chip.map` 的应用对象是 `iic_slave.o`。因此当前保存的 AXF/map/build log 不是专用 Master 固件的构建证据。
- Word 文档声称有 PAD8/9 上 A5/5A 连续 Master/Slave 实测，但随附构建物不能独立复现这项 Master 测试。需把实际 Master target、AXF、map、源文件哈希和运行日志绑定起来后，才可将其作为可复现基线。

## 时钟定义冲突

- ARM `cj32l01xx_rcc.h`：`I2C_PCLK = 1 << 5`。
- ARM `cj32l01xx_rcc.c`：`PeriCLK_Cmd()` 对 `M0_SYSCTRL->PCLK_EN` 执行 `WRITE_BIT(..., pclk, sw)`；所以该 API 路径实际选择 bit5。
- 同版本 `cj32l01xx.h` 却定义 `SYSCTRL_I2C_PCLK_EN_Pos = 2`。这是 SDK 头文件内部矛盾。Word 文档和 RISC-V 数字设计说明均记 I²C PCLK 为 bit5；RISC-V 项目已有实物 CLKEN=`0x21` 读回，但这仅证明寄存器值，不单独证明门控后的 I²C 事务工作。
- 对 RISC-V 测试以该芯片版本数字设计手册为定义依据，保留 bit5；不要复制 ARM 头文件里孤立的 bit2 宏，也不能把 ARM SDK 的 RCC 定义视为无版本差异的权威。

## 与 V102 实测的关系

- V102 读回的 DIV0/1=`0x3E7`、HOLD=5、MODE=Master、FIFO 空态、地址 `0x3C`、Pad8/9 AF3/开漏/上拉/释放，与 ARM 主机的核心设置相符；不同地址是因为 OLED 与 ARM 样例的 0x50 Slave 不同。
- V102 发一个 OLED 控制字节后，`TX_NUM=1`、`WORK=1`、`DATA_seen=0`、RAW=0；一次 STOP 后仍不变。此状态与 ARM 文档描述的 `TX_NUM=0, WORK=1, DATA=1`（FIFO 已耗尽、等待软件 STOP）不是同一内部阶段。
- 主要执行差别：ARM CPU 运行并在事务期间紧密轮询；V102 由 OpenOCD/SBA 写 FIFO，hart halted 后由调试器离散采样。离散采样无法捕获短暂状态；但持续 `TX_NUM=1` 仍说明截至采样未观察到 FIFO 出队。
- V93 已能加载并校验 SRAM canary，但不能把 PC 设置为 SRAM 入口，CPU 实际执行未确认。因此不可宣称当前已复现 ARM 的 CPU 轮询过程。

## 证据等级

- **源码/工程事实**：以上路径、宏、写寄存器顺序和构建设置可从保存文件复核。
- **报告中的实物声称**：Word 文档对 A5/5A 通信的描述；缺少对应 Master 构建物关联证据。
- **RISC-V 实物事实**：以 V102 原始日志为准：寄存器配置读回成功，但单字节未出队，帧未完成。
- **未知**：CPU halted 是否会影响目标 I²C 时钟/控制器推进；无真实流片 I²C IP 内部握手波形可判断。

## 关键文件 SHA-256

| 文件 | SHA-256 |
|---|---|
| `CY63300_测试样例/IIC_Master.c` | `50704B5EBF0D9573F8EED23566AE5235B500EFB195C0C19D72E7813F165BD4E7` |
| `CY63300_测试样例/Device_lib/src/cj32l01xx_i2c.c` | `CC40138708B32C56F161005912AD198D7A3C567255C3FC61FB215EC845FFA803` |
| `63300材料/..._cs_master/DRIVER_LIB/src/cj32l01xx_i2c.c` | `0CB18540CFD2009A65137F86A2C06F94A26B5BE759287F8A91345223A086C379` |
| `CY63300_测试样例/Device_lib/inc/cj32l01xx_rcc.h` | `9275E8BE8CDECDE365E1CC7F3BA7408AA82672E19EC011DCB43667C767C344DA` |
| `63300芯片测试文档.docx` | `D726D184F469DCB1738F30A1C18DBB1EAFD7715C490D9553A44643AA70195465` |
| `CY63300_测试样例/Chip.uvprojx` | `5485E4420679E0868B5F85BECB1D4CF8DBC3E0B20D7622B2E89E995693D40590` |
| `CY63300_测试样例/Listings/Chip.map` | `5A4A18455D9472DD1B78E9FC645D3B7D70F6EB22F1D78CE5C9E28045A454E74F` |
| `CY63300_测试样例/Objects/Chip.build_log.htm` | `655A8C4F850ABD1E60A30F6AFF24EA96380EDBB59D2E45CB3CF6856F1C09505D` |
