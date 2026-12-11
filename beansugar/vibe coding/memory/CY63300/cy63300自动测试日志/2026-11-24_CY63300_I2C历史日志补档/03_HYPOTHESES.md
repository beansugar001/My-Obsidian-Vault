# I²C 未通信的根因假设与证据

> **2026-11-05 更新：** 原表中 H1 的“暂停 I²C MMIO”结论已经过时。V7.8按 V4.4 SBA访问顺序后成功修改时钟、DIV0并恢复；V8.3/V8.4B/V8.4C 也成功配置 FIFO 和 I2C_EN。V8.0B–G 已证明实际芯片原先的 Pad8/PB2、Pad9/PB3 配置不是 I²C AF3/开漏/上拉，后续已按 ARM 方式配置并读回。当前主要未决项转为外部从机接线/供电/地址、真实波形和 FIFO→START 协议。参考 RTL仍不是流片版证明。

| 编号 | 假设 | 支持证据 | 反证/未知 | 判别实验 |
|---|---|---|---|---|
| H1 | SBA目标写入受访问顺序/状态影响，部分阶段读回旧值 | V7.6时钟和SRAM写未见；V7.8按V4.4连续SBADDRESS0→SBDATA0访问后，SYSCTRL时钟、I²C DIV0及恢复均成功；V8阶段也成功配置GPIO/FIFO/MODULE_CTRL | 仍无流片版内部grant/ready/commit信号；Program Buffer postexec问题独立存在 | 保留V4.4顺序；后续每个阶段仍要独立读回；SBCS clean不单独证明目标提交 |
| H1a | Debug Module 的 Program Buffer postexec未实际执行或不可观察 | V7.7 `addi x7,x7,1` 命令无cmderr、hart仍halted，但x7未改变；CPU SW到SRAM图样也未见 | Program Buffer可能只写、无法读回；未捕获内部执行/总线波形；OpenOCD与ASIC对postexec支持仍需核实 | 对照芯片正式DM实现说明与供应商的已知可运行postexec测试；暂不把CPU-store路径当作SBA写对照 |
| H1b | Abstract写DPC可能改变Hart运行/复位状态 | V7.7 CPU-store阶段在DPC同值恢复写后，最后DMSTATUS由halted `0x00430382`变成`0x00430C82`；参考RTL对DPC写置dm_reset_req并标running | 单次关联证据；真实流片DM RTL未知；OpenOCD关闭前也可能有其它调试器状态影响 | 暂停任何DPC写入；向供应商确认DPC abstract-write语义；未来若需验证，先设计不写DPC的对照 |
| H2 | 之前部分测试在I²C时钟关闭或复位条件未知时访问 APB | V7.8/V8.1–V8.4阶段读回当前CLK=0x21、RST=0；ARM MasterInit先开PCLK | 不等于系统时钟实测；约195.1kHz是按手册推算，未用示波器量测 | 发事务前再只读核对CLK/RST；用示波器量测实际SCL |
| H3 | Pad mux/引脚组错误 | V8.0B实测初始Pad8/PB2、Pad9/PB3均AF0；V8.0G写后读回AF3；手册只有Pad8 SCL标(io) | 载板到外接插座的板级走线和物理接触仍需检查 | 外设确认后在板端CH1测SCL、CH2测SDA；对应芯片端检查波形 |
| H4 | 开漏/上拉/总线连接问题 | V8.0D/G实测OSOD=0x0C，PUPD=0x300，IDR[3:2]=11；数字高电平由内部pull-up即可造成 | 外部pull-up阻值、电压、上升时间、板级连接和从机供电未核实 | 查原理图/模块引脚，确认共地/外部上拉；示波器测空闲电平和上升沿 |
| H5 | 主机寄存器初始化顺序/STOP/FIFO语义不正确 | ARM MasterInit提供寄存器顺序；RISC-V手册 START/FIFO触发说明不足；不同样例地址/EN顺序不一致 | 暂无按干净基线、Pad8/9且带示波器的实物完整初始化波形 | 按轮询 Master样例结构分阶段配置；第一事务用明确只读寄存器；逐位记录 FIFO 与状态 |
| H6 | SBA桥/APB5桥或 I²C寄存器写使能电路异常 | 历史 APB I²C/FIFO写回失败而SYSCTRL时钟写曾成功 | 同一阶段时钟/PADMUX/复位/SBA状态未全部被隔离；无真实互联/外设RTL | AHB clock gate 与 APB I²C DIV0 单写分开确认；必要时用其他已安全、已审明的APB只读/可逆寄存器对照 |
| H7 | 外部从机或地址问题 | OLED已判坏；历史候选MPU9250模块；当前Pad8/9逻辑读高 | 当前具体模块、供电、AD0地址状态、板级布线尚未确认；无ACK证据 | 不扫未知地址；确认器件与地址后只读该器件文档明确的身份寄存器 |

## 当前优先级

当前先不做未知从机地址事务。写路径和控制器寄存器阶段已通过实物读回；Program Buffer/DPC风险仍保留为独立问题，不能用它替代SBA实验。等待从机型号、供电、接线和地址确认，然后以示波器/逻辑分析仪抓取单笔只读身份寄存器事务。

不能将“读取SBCS无错误”当作桥事务已提交证据；不能将模型仿真PASS当作实物PASS；不能将TDO/JTAG IDCODE正确推成I²C链路正常。
