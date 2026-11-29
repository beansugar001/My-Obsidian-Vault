# V108 Pad9/GPIOB3 对照测试计划

## 目的

V105 中 GPIOB[2]/Pad8 的 OSOD、DIR 写入能读回变化，但用户在开漏低保持期间没有看到 Pad8 电压下降；V104/V107 中 IDR 也多次读低。下一步用同一 GPIOB 端口的 Pad9/GPIOB[3] 作对照，判断异常是否局限于 Pad8，还是 GPIOB 到 Pad 的输入/输出路径整体不符合文档。

本测试仍不发送 I²C 地址或数据。注意：SCL 保持高时 SDA 从高拉低再释放，会在 OLED 线上形成 START 后 STOP（中间没有地址/数据）。这不会向 OLED 写寄存器，但属于一组总线边沿；如不接受该边沿，本阶段停止，不驱动 Pad9。

## 依据及证据边界

- 《CY63300 数字设计说明》：Pad9 映射 GPIOB[3]；GPIOB 基址 `0x40000100`。ODR=`+0x00`、DIR=`+0x04`、IDR=`+0x50`、CS_TYPE=`+0x54`、OSOD=`+0x58`、PUPD=`+0x5C`、AFR1=`+0x68`、AFR2=`+0x6C`。DIR=0 为输入，DIR=1 为输出；输入态 IDR 应反映外部引脚电平。
- Pad9 的数字复用 0 对应 GPIOB[3]。目标位掩码 `0x08`；AFR1 对应字段为 `[11:9]`，AFR2 对应字段为 `[7:6]`。
- ARM GPIO 驱动的 `GPIO_Init_b()` 直接设置 DIR，`GPIO_Init()` 配置 DIR/OSOD/PUPD，`GPIO_AlternateFunction()` 设置数字 AFR，`GPIO_ReadBit()` 读取 IDR。ARM 通用软件 GPIO 示例对 GPIOB5 用 AF0；未找到能够证明当前 RISC-V die 的 Pad9 实际键合和 Pad mux 电气连通的 ARM 实物证据。
- 没有真实流片 GPIO/Pad RTL；参考 GPIO RTL不作为芯片实现的证明。

## 示波器接线与观察

1. CH1 保持接绿色载板 **Pad8/SCL**，CH2 探头尖端接绿色载板 **Pad9/SDA**；两路地夹都接同一目标板 GND，不要夹在 DAPLink 信号线上。
2. 两路探头倍率与示波器通道设置一致（探头 ×10 时通道 ×10），DC 耦合，约 1 V/div；CH2 设下降沿触发，阈值约 1.5 V，时基先设 500 ms/div，准备好后按 Single。CH1 用作 SCL 参考。
3. 先观察 CH2/SDA 当前是否稳定在约 3.3 V。若不是稳定高、探头接触不稳或 GND 不共地，停止，不运行脚本。GPIO IDR 与物理电平可能矛盾，因此仅以示波器的实际 SDA 基线作为电气准入条件。
4. 执行期间观察 CH2/SDA 是否出现约 1 秒低电平，再回到高电平；CH1/SCL 应维持高电平。脚本不提供仪器捕获文件，结果需由用户报告。

## 进入条件

新建唯一阶段和 marker；不复用 V105/V106/V107 marker。OpenOCD、探针序列号、IDCODE 正确；最多一次 `halt 2000`，确认 hart halted、DMSTATUS halted、SBCS idle/error-free。

实测只读检查：

- PERI_RST=`0`。
- GPIO 时钟 bit0 已开；否则单独终止本阶段，不能在本脚本内隐式改时钟。
- I²C 时钟 bit5=0。若为 1，本阶段停止，不读 I²C 内部寄存器，也不改 I²C 配置。
- GPIOB ODR bit3=0、DIR bit3=0、OSOD bit3=0、PUPD 对应位为默认值、AFR1[11:9]=0、AFR2[5:4]=0。
- GPIOB IDR bit3 与示波器读数作基线记录；若二者矛盾，仍允许本测试继续做输出对照，但必须把该矛盾记为结果，不据 IDR 读数臆测物理高低。
- GPIOB2/PB3 其他位原样保留；不做全寄存器覆盖以外的无关改动。

任一前置条件不满足、总线未空闲高、状态/IDCODE异常、SBA busy/error，立即停止，目标写入数 0。

## 唯一受控动作

GPIOB[3]/Pad9 采用开漏拉低，绝不主动驱高：

| 顺序 | 写入地址 | 唯一允许的改动 | 验证 |
|---|---:|---|---|
| 1 | `0x40000158` OSOD | 仅置 bit3，原值之外只允许 `| 0x08` | 独立读回 OSOD bit3=1 |
| 2 | `0x40000104` DIR | 仅置 bit3，原值之外只允许 `| 0x08`；ODR bit3 必须预先确认是 0 | 独立读回 DIR bit3=1，示波器观察低约 1 秒 |
| 3 | `0x40000104` DIR | 恢复原输入值，仅清回本阶段的 bit3 | 独立读回 DIR bit3=0，线释放；等待约 1 秒，示波器观察回高 |
| 4 | `0x40000158` OSOD | 仅在步骤3确认恢复输入后，恢复原 OSOD 值 | 独立读回 OSOD bit3=0 |

目标 MMIO 写预算最多 4 次；每笔写后立即检查 SBA 状态和独立读回。禁止写 ODR、PUPD、AFR1/2、PERI_RST、I²C FIFO、MODULE_CTRL/I2C_EN、Flash/NVR；禁止复位、resume、自动重试及清除错误位。

## 失败和恢复

- OSOD 或 DIR 写后读回不符、SBCS 出错、连接中断：立即停止，不发后续实验写入。
- **DIR 恢复失败时不要清 OSOD**，保留开漏状态，避免像 V105 那样在 DIR 仍输出低时把开漏切为推挽；停止脚本并提示用户完全断电重上电。该断电只在 DIR 恢复失败时进行；重上电后先新阶段只读核实 GPIO 默认态。
- 断电重上电后，GPIO 时钟及 PAD/GPIO 寄存器返回初始状态，以新阶段重新读取。不要在同一 marker 重试。

## 结果判读

| Pad9 示波器结果 | 读回结果 | 解释/下一步 |
|---|---|---|
| 拉低后释放回高 | IDR 也随低/高变化 | GPIOB3→Pad9 输入/输出路径正常；优先调查 Pad8 专有绑定/复用或 Pad8 读回路径，再向供应商核实 die revision/Pad table。 |
| 拉低后释放回高 | IDR 保持低 | Pad9 输出通路可达，GPIO IDR 输入采样/输入 mux 可疑；后续查 PAD 输入通道。 |
| 未拉低 | OSOD/DIR 均读回置位 | GPIOB3→Pad9 输出路径或芯片/绑定映射存在问题；停止 I²C OLED 事务并提交手册/实测证据给芯片方。 |
| 低后未释放 | DIR 清零未读回 | 依照上面的失败恢复处理，不继续测试；断电重上电恢复。

即使 Pad9 对照通过，也只验证一根 GPIO 路径；不等于硬件 I²C 已修复。I²C FIFO 卡住仍需在 Pad 路径可信后另做事务测试。

## 当前状态

本文件只规划 V108，没有执行 GPIOB3 写入。执行前需要用户把 CH1 从 Pad8 移到 Pad9 并确认 Pad9 当前稳定高；无需预先插拔。若用户不接受 SDA 上的 START/STOP 边沿，则取消该对照，改为查询芯片方 Pad mux/绑定信息。
