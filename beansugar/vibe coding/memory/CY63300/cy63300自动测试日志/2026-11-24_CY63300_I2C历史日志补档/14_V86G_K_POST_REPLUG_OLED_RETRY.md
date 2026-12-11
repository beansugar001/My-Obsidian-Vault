# V8.6G–K：重新插拔后重建与 OLED 单帧复测

日期：2026-11-05（Asia/Shanghai）  
目标：在用户重新插拔、且不接示波器的情况下恢复安全基线并尝试一次 OLED 命令。  
总体结论：JTAG 与寄存器配置恢复成功；I²C 数据发送仍未完成。阶段 K 按停止条件结束。

## 分阶段结果

| 阶段 | 结果 | 目标写次数 | 关键读回 | 合并日志 SHA256 |
|---|---|---:|---|---|
| `BBX_V86G_POST_REPLUG_READONLY_01` | `BLOCKED_I2C_CLOCK_OFF`（只读基线有效） | 0 | IDCODE `0x1E200A6F`；DMSTATUS `0x00430382`；SBCS `0x20040404`；CLKEN `0`；RST `0` | `BC6B78EC4D7814E5B6B2CAB940F7777B3A0660917C9560B00763573680018D9B` |
| `BBX_V86H_POST_REPLUG_CLOCKS_ON_01` | `PASS_CLOCKS_ON_I2C_RESET_IDLE` | 1 | CLKEN=`0x21`；RST=`0` | `2DFBDCD4EFF0A58061E8C06F32DEBBFA5C0A60F0E22AF4BE87F5A4DBCEA568FC` |
| `BBX_V86I_POST_REPLUG_PADS_01` | `PASS_PAD8_PAD9_RELEASED_AF3_IDLE` | 5 | PB2/Pad8、PB3/Pad9 AF3、开漏、上拉、释放高 | `31A103F14EF78200C496085DD335CC00A1F2D0D2C5248C242BD9347434EA20DD` |
| `BBX_V86J_POST_REPLUG_CONTROLLER_READY_01` | `PASS_CONTROLLER_READY_NO_TRANSACTION` | 3 | FIFO 空 `0x05`；ADDR=`0x3C`；MODULE_CTRL=`0x0F`；STA/RAW=`0` | `007E104D3BC9B2952AA139A193E719D39222D176174FDA6A76D49CB3AAF86EA8` |
| `BBX_V86K_OLED_DISPLAY_OFF_01` | `FAIL_OR_UNKNOWN` | 3 | 2 个 TX FIFO 字节后 FIFO=`0x104`、STA=`0x01`、RAW=`0`；一次 STOP 请求 | `D1C30671F162C8E391424B134C4768BB3781DAB5992439753629CADF9CA43349` |

所有运行目录和独立 marker 保存在 `runs/`、`markers/`，没有覆盖此前 V8.6F 的失败证据。V8.6F 因 JTAG scan-chain 全零而目标写数为 0；本轮重新插拔后 V8.6G 起 JTAG 恢复正常。

## V8.6K 事务详况

前置检查全部通过：探针序列号匹配、IDCODE 正确、CPU halted、DMSTATUS 与 SBCS 正常；`PERI_CLKEN=0x21`、`PERI_RST=0`；I²C `MODULE_CTRL=0x0F`、FIFO=`0x05`、DIV0/1=`0x20/0x30`、MODE=1、MCTR=0、HOLD=5、ADDR=`0x3C`、STA/RAW=0；GPIOB Pad8/9 为 AF3/开漏/上拉/输出释放，IDR=`0x2C`。

唯一一帧内容为：

```text
地址 0x3C（7-bit）
TX FIFO: 0x00（SSD1306 命令控制字）
TX FIFO: 0xAE（Display OFF）
STOP: MCTR 写 0x02 一次
```

两字节写入后，60 轮有限轮询均读到 `FIFO_STA=0x104`、`I2C_STA=0x01`、`RAW_INTR_STA=0`。与初始空 FIFO `0x05`、写入两字节后应有两个待发字节相较，计数在首次采样时为 1，之后未继续变化；`I2CM_WORK=1`，`I2CM_DATA=0`，未看到 NACK/仲裁错误标志。脚本随后只发出一次 MCTR STOP 请求，SBA 无错误；但事务没有达到脚本成功条件，也没有对 STOP 后的 I²C 状态再次采样。

因此：**不能证明 OLED 收到地址、ACK、控制字或命令，也不能证明 STOP 已在线路上完成。** 未连接示波器；本轮不要求用户把探头靠近电脑，避免短路风险。OLED 是否有视觉变化未作为机器采样项。

本阶段三次目标 MMIO 写分别是地址 `0x40002808` 的 `0x00`、同地址的 `0xAE`，以及地址 `0x40002828` 的 STOP 值 `0x02`。没有复位、恢复、重试、CPU resume、Flash/NVR 操作或断电操作。

## 解释与后续边界

这次排除了“本轮 JTAG 完全不可用”“外设时钟关闭”“Pad8/9 尚未配置”以及“控制器未使能/地址未写入”这些前置阻断，但**没有证明** START、地址字节、ACK 或 SCL/SDA 波形。FIFO 只剩一个字节且 WORK 保持 1 说明事务推进停滞；因为没有波形，也没有 DATA/NACK 事件，无法确定卡在地址阶段、位/字节阶段还是 IP 的启动/握手流程。

阶段 marker 已消费，不可复跑。当前 TX FIFO/WORK 状态不得继续追加数据。下一步不要再发 OLED 字节；先根据原厂数字设计说明和 ARM 主机源码核对流片版的 START 触发、`ADDR` 字段实际编码、`MCTR.STOP`/STOP_MODE 对 FIFO 连续发送的约束。若仍无法从资料确认，需向芯片供应方索取主机事务时序说明或可观测的测试程序；再另行决定是否由用户安全地恢复到上电基线。无需为了推进而让用户把示波器探针靠近电脑主板。
