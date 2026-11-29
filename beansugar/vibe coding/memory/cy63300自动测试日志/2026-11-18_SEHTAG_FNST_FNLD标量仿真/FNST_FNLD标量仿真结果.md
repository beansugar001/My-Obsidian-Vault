# CY63300 FNST / FNLD 标量仿真

以本地 Repo_Fanglongrui 提交 189fff578a44b61a328af08e32e60ac890b19a91 为输入，使用 Icarus Verilog 12。保留原版 RTL。只使用普通 32 位数据，未构造带标签指针，未连接硬件。

| 对照 | 实测 |
| --- | --- |
| 原版完整 SoC | FNST 对 0x1000020C 发出一次写入，普通 LW 读回 0x1234ABCD。随后 FNLD 使用相同地址操作数访问 0x2000020C，进入参考 SoC 的定时器从端口，读数据为 0。500 周期观察窗内 FNLD 无 ready，目的寄存器仍为初始化值 0xFFFFFFFF。 |
| 原版 CPU 加普通内存响应模型，返回非零 | 同一 FNLD 地址返回 0x5AA55AA5，状态机结束，目的寄存器读回 0x5AA55AA5，标签为 0。 |
| 同一模型同一地址，返回零 | FNLD 停在 WAIT_DATA，ready 为 0，目的寄存器保持 0xFFFFFFFF。独立 CPU 测试台未接完整 RIB 的 stall 回路，后续通用寄存器标记可变化；该组按 FNLD 状态和目标寄存器判定。 |

FNST 常量 RAM_BASE_ADDR=0x10000000，FNLD 常量 RAM_BASE_ADDR=0x20000000，原版 SoC 的两条指令并不共享这次测试所用的存储字。FNLD_WAIT_DATA 以 mem_rdata_i != 0 为接收条件，因此即使是已知合法的零数据也无法完成。这两个现象解释了完整 SoC 的标量往返失败。

若后续开展实物，优先独立验证 FNLD。从 CY63300 文档确认的 SRAM 测试区读一个事先写入并经普通 LW 校验的非零标量。该实物结果只判断标量读取链路。一旦确认物理地址和读回正常，才能考虑合法指针恢复流程。真正支持零值需要用总线的数据有效或完成信号作为采样条件，并核对读写两条指令的实际 SRAM 地址映射。

run.ps1 依次运行三个可复现对照。initial_roundtrip_failure.log 保留初次仿真的未通过记录。日志中的 PASS diagnostic 表示诊断断言得到预期结果，完整 SoC 的 FNST/FNLD 功能往返仍为 FAIL。
