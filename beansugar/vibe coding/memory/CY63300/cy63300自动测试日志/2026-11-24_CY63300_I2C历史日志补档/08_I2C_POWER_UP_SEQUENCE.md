# CY63300 I²C 上电与控制器使能步骤

记录日期：2026-11-05  
适用目标：CY63300 RISC-V，主机模式，Pad8=SCL、Pad9=SDA  
证据类型：分别标注数字设计手册、ARM 参考流程、真实芯片实测；本文件不把“控制器能使能”写成“总线已通信”。

## 先区分三种“上电/使能”

1. **板级电源**：USB/板载电源给 CY63300 的 VDD/VDD_IO 供电；外部 I²C 模块也需要自己的兼容电源，并与 CY63300 共地。软件寄存器不能代替这部分供电。板级电源是否存在，应测电源引脚/电源轨。
2. **I²C 外设时钟**：`PERI_CLKEN[5]` 让时钟进入 I²C 外设。时钟关闭时，I²C 内部寄存器读数不能直接当作有效控制状态。
3. **I²C 控制器使能**：`MODULE_CTRL[0] = I2C_EN` 让 I²C 控制器工作。置位本身不等于发出 START；只有继续给 TX FIFO 装入事务命令后，才会进行总线访问。

因此，“芯片有电”“I²C 时钟开了”“I2C_EN 开了”“从机 ACK”是四个不同的证据点。

## 芯片侧推荐顺序

下列顺序遵循 RISC-V 数字设计手册与 ARM `IIC_Master.c` 的主机流程，并结合本项目已完成的真实芯片读写结果。实际执行时每一步仍应在同一 OpenOCD 会话内记录前值、写值和独立读回；遇到异常就停止，不复位、不自动重试。

### 0. 板级供电和总线静态条件

- 给 CY63300 和外部从机正常供电；确认两边共地，SCL/SDA 上拉到与芯片 IO 兼容的电压。
- 目标连接：Pad8/PB2 为 SCL，Pad9/PB3 为 SDA。确认外设型号、地址脚和 7-bit 地址。
- 示波器先确认两线空闲高、没有持续低电平。内部 GPIO pull-up 读高不能代替外部上拉和波形检查。
- **当前外设更新：**用户确认当前接入 4 针 OLED，GND/VCC=3.3 V/SCL→Pad8/SDA→Pad9 接线正确且 OLED 本身可用。配套手册将模块识别为 SSD1306 I²C；首次事务和地址说明见 [`09_OLED_SLAVE_PROFILE.md`](09_OLED_SLAVE_PROFILE.md)。

### 1. 确认调试链路和目标状态

- 通过 CMSIS-DAP 连接唯一 TAP，检查 IDCODE=`0x1E200A6F`。
- 必要时在当前会话最多发一次 `halt 2000`，随后确认 CPU halted、DMSTATUS halted、SBCS idle 且无错误。
- 不发 reset/resume，不触碰 Flash/NVR。
- **状态：本项目多轮实测通过；每个新阶段仍需重新检查。**

### 2. 打开 GPIO 与 I²C 外设时钟

- `PERI_CLKEN = 0x4002180C`：bit0 为 GPIO 时钟、bit5 为 I²C 时钟。目标组合为 bit0/bit5 均为1；本项目受控读回为 `0x21`。
- 按芯片手册用保留其他位的读改写方式；写后独立读取并核对。不要照抄 ARM 头文件中与 RISC-V 手册冲突的时钟/复位定义。
- **实测：V7.8 打开 bit5、V7.9 打开 bit0，最终读回 `PERI_CLKEN=0x21`。**

### 3. 检查复位状态

- `PERI_RST = 0x40021810`，RISC-V 手册 I²C 复位位为 bit5；期望 bit5=0，即未处于复位。
- 本项目读回 `PERI_RST=0`。这一步只读检查；本路线不需要主动脉冲复位。
- ARM 参考 RCC 中的 I²C reset bit 定义与 RISC-V 手册冲突，以 RISC-V 手册为准。

### 4. 设置 Pad8/Pad9 电气属性和复用

Pad8/PB2、Pad9/PB3 对应 GPIOB bit2/bit3。推荐先预置释放高，再设置开漏和上拉，再设输出方向，最后切换 I²C AF3：

| GPIOB 寄存器 | 地址 | 目标字段/值 | 含义 |
|---|---:|---:|---|
| ODR | `0x40000100` | bits[3:2]=`11`，合并值 `0x0C` | 开漏输出 latch 预置高，即释放总线 |
| OSOD | `0x40000158` | bits[3:2]=`11`，值 `0x0C` | PB2/PB3 开漏 |
| PUPD | `0x4000015C` | 上拉 bits[9:8]=`11`，值 `0x300` | PB2/PB3 内部上拉 |
| DIR | `0x40000104` | bits[3:2]=`11`，值 `0x0C` | 配成开漏输出方向；ODR 保持高则线路释放 |
| AFR1 | `0x40000168` | PB2/PB3 两个 3-bit 字段均为3，合并值 `0x6C0` | Pad8/Pad9 选择 I²C AF3 |
| IDR | `0x40000150` | 只读检查 bits[3:2] | 两线当前逻辑采样值；高不代表波形已验证 |

- **实测：** V8.0B 初始读到 AF0、非开漏、无上拉；V8.0C–V8.0G 逐项配置后读回 ODR/OSOD/DIR/PUPD/AFR1 正确，IDR bits[3:2]=`11`。
- ARM 样例对 Pad8/PB2、Pad9/PB3 使用 AF3、开漏和 pull-up；与 RISC-V 手册复用表在这组引脚上吻合。

### 5. 检查 I²C 基本配置与空闲 FIFO

- I²C 基地址 `0x40002800`，手册归属 APB5。
- 当前已读回：`CLK_DIV0(+0x10)=0x20`，`CLK_DIV1(+0x14)=0x30`；`MODE(+0x20)=1`（master）；`I2CM_CTRL(+0x28)=0`；`HOLD(+0x38)=5`；`FIFO_STA(+0x0C)=0x05`（TX/RX 空）。
- 名义 PCLK 16 MHz 时，手册公式 `FSCL=FPCLK/(DIV0+DIV1+2)` 推算约195.1 kHz；这是按寄存器和时钟选择推算，真实 SCL 频率尚待示波器量测。不要把 OpenOCD adapter 的 100 kHz 当成 I²C SCL 频率。
- ADDR(+0x24) 当前复位读数为 `0x133`，不是已确认的目标从机地址。手册对 ADDR 的主从语义描述不够清楚；ARM 7-bit API 使用 raw 地址，后续地址必须依据实际器件确认。

### 6. 启用 TX/RX FIFO，但保持 I2C_EN 关闭

- `MODULE_CTRL=0x40002800`：bit2=`TX_FIFO_EN`，bit3=`RX_FIFO_EN`，bit0=`I2C_EN`，bit1 是保留只读且读回1。
- 在控制器禁用状态下只置 FIFO 位；有效读回值为 `0x0E`（保留位bit1也显示为1），FIFO_STA 仍应为 `0x05`。
- **实测：** V8.3 从有效值 `0x02` 使能两 FIFO，最终读回 `MODULE_CTRL=0x0E`，FIFO 为空，I2C_EN=0。

### 7. 设置从机地址，再使能 I²C 控制器

- ARM 主机样例的顺序是：MasterInit 配置时钟/分频/MCTR/HOLD/FIFO/MODE → `I2C_SetAddr()` → `I2C_Cmd(ENABLE)` → 清已知旧状态 → FIFO 事务。
- 因此实际通信准备时，应先确认 FIFO 空、控制器 idle、地址模式为7-bit，再把已知 raw 7-bit 从机地址写到 `ADDR(+0x24)` 并独立读回；本项目暂不猜地址。
- 然后仅置 `MODULE_CTRL[0]`，即将有效值 `0x0E→0x0F`；确认读回 `0x0F`、`I2C_STA(+0x3C)=0`、FIFO 为空、SCL/SDA 仍空闲高。
- **实测：** V8.4B 在地址仍为默认值的前提下单独验证 I2C_EN 开关，`0x0E→0x0F` 读回两次成功且没有 START；V8.4C 随后 `0x0F→0x0E`，恢复到待设置目标地址的安全准备状态。正式事务仍须遵循 ARM 的“地址先于 EN”顺序。

### 8. 发起事务才会访问外部从机

- ARM 样例以 TX FIFO 第一个数据项启动传输；寄存器指针、`RESTART|READ`、READ 字节控制项以及 STOP 的准确次序，按器件协议和芯片手册核对。
- 当前已确认的外设是 OLED，不再使用 MPU 的身份寄存器读方案。第一次事务应按 OLED 专项文档发送有限的写命令，并用示波器/逻辑分析仪观察 START、地址+W、ACK、控制字、命令和 STOP；地址 ACK 成功后再准备完整初始化/显示图案。
- 收到 NACK、地址错误、仲裁丢失、FIFO 状态异常或超时后立即停止；不换地址、不重复发送。若 controller 已进入 active 状态，按 ARM 流程最多请求一次 STOP 以释放总线，记录后结束。
- **状态：**V8.5 已试发一帧，但 TX FIFO 未消费且 STOP 未完成；当前不发新 START，先按 [`10_V85_OLED_FIRST_FRAME_RESULT.md`](10_V85_OLED_FIRST_FRAME_RESULT.md) 处理非空闲状态。

## 当前实物状态快照

最后一次有日志证据为 `BBX_V84C_I2C_CONTROLLER_ENABLE_01`：

```text
PERI_CLKEN = 0x00000021   # GPIO 与 I2C 时钟开
PERI_RST   = 0x00000000   # I2C reset bit5 释放
MODULE_CTRL= 0x0000000E   # TX/RX FIFO 开，I2C_EN 关
FIFO_STA   = 0x00000005   # TX/RX 空
DIV0/DIV1  = 0x00000020 / 0x00000030
MODE       = 0x00000001   # Master
I2C_STA    = 0x00000000   # I2CM idle
RAW_INTR   = 0x00000000
GPIOB      = OSOD 0x0C, PUPD 0x300, AFR1 0x6C0  # V84C重新读回
GPIOB ODR/DIR = 0x0C / 0x0C                    # V80F读回；后续阶段未修改这两项
GPIOB_IDR[3:2] = 0b11                           # V84C数字输入高；非示波器证据
```

这说明 I²C 时钟已经能开启、I2C_EN 已经通过单独实测开启验证；按最后记录，当前 I2C_EN 是关闭的。下一次实验应先重新只读核验上述状态，再按“确认从机 → 写地址 → 使能控制器 → 单笔只读事务”的顺序执行。

## 来源与证据文件

- **[MANUAL]** `D:\project\RISCV-63300\数字设计文档.pdf`，A0，SHA-256 `14D217528EA859D4170A93182DF949D232A4D91860156CDE38669D581224EBCC`；I²C/SYSCTL/GPIO/复用章节按 `01_SOURCES.md` 页码引用。
- **[ARM]** `D:\project\63300\CY63300_测试样例\IIC_Master.c`，SHA-256 `50704B5EBF0D9573F8EED23566AE5235B500EFB195C0C19D72E7813F165BD4E7`；驱动与宏冲突见 `01_SOURCES.md`、`02_REGISTER_FLOW.md`。
- **[SILICON]** V7.8–V8.4C 原始日志、每阶段命令/哈希/marker 见 `runs/`、`markers/`；进度汇总见 `06_PROGRESS_20261105.md`。
- **[RTL/MODEL]** 没有确认属于本流片版本的 I²C IP RTL；行为模型不能替代实物 ACK/波形证据。
