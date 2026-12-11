# CY63300 I²C OLED “Hello”显示方案

记录日期：2026-11-05  
目标：在 CY63300 的 I²C 控制器完成初始化后，让当前 4-pin SSD1306 OLED 显示 `Hello`。  
本次完成内容：审查 STM32 例程并制定方案；**没有访问芯片，也没有执行任何硬件操作。**

## 1. STM32 例程实际怎么驱动 OLED

工程：`D:\project\stm32\4-1oled`，Keil 工程目标 `STM32F103C8`。相关代码：

- `Hardware/OLED.c`：I²C 与 OLED 驱动。
- `Hardware/OLED_Font.h`：ASCII 8×16 字模表 `OLED_F8x16`。
- `User/main.c`：初始化 OLED 并显示样例文本。

### GPIO 位模拟 I²C

`OLED.c` 的 `OLED_I2C_Init()` 把 PB8 配为 SCL、PB9 配为 SDA，两脚均为开漏输出并释放为高。它没有用 STM32 硬件 I²C 外设；软件依次控制 GPIO 产生 START、时钟和 STOP。

每次 `OLED_WriteCommand(c)` 都发一帧：

```text
START → 0x78 → 0x00 → c → STOP
```

`OLED_WriteData(d)` 都发一帧：

```text
START → 0x78 → 0x40 → d → STOP
```

`0x78` 是 8 位地址字节，换成 CY63300 ADDR 所用的 7 位地址为 `0x3C`。配套模块原理图注明地址绑带的另一种状态会用 `0x7A`，即 7 位 `0x3D`；但当前先使用例程所用默认值 `0x3C`，不做地址扫描。

`OLED_I2C_SendByte()` 按 MSB 优先发送 8 位后再产生第 9 个时钟，但源码注释明确说不采样 ACK。因此 STM32 工程可作为已知可用的显示协议/初始化参考，ACK 证据仍要由 CY63300 的 NACK 状态和 SDA 波形验证。

### OLED 初始化与 Hello 的真实调用

`OLED_Init()` 先延时，然后依次发以下 23 个命令/参数字节：

```text
AE, D5, 80, A8, 3F, D3, 00, 40, A1, C8, DA, 12,
81, CF, D9, F1, DB, 30, A4, A6, 8D, 14, AF
```

这设置显示时钟、多路复用率、偏移、扫描方向、COM 配置、对比度、预充电、电荷泵和显示开关。随后 STM32 版 `OLED_Init()` 调 `OLED_Clear()`，逐页清除 128×64 的 1024 个 GDDRAM 字节。按当前 `OLED_WriteData()` 实现，这是 **1024 次独立 I²C 帧**，不是一次数据突发。

`OLED_ShowString(line,column,text)` 对每个字符调用 `OLED_ShowChar()`。字符为 8×16 点阵，分成 page 0/1 各 8 个数据字节：每个字符先后写两页光标，再分别发送 8 个上半部和 8 个下半部数据字节。`main.c` 当前样例为 `OLED_ShowString(1, 3, "HelloWorld!")`；本项目目标改为 `OLED_ShowString(1, 1, "Hello")`。

若完全照搬 `OLED_Init()` 的清屏以及 `OLED_ShowString()` 的逐字节帧，一次 “Hello” 总计约 1,181 帧：初始化 23 + 全屏清除 1,048（24 个光标命令帧 + 1,024 个数据帧）+ Hello 字符 110 帧。对 OpenOCD/SBA 调试而言过于繁琐。因此本项目分两步：先按 ARM 顺序解决 CY63300 的单帧发送；再按 SSD1306 I²C 控制字协议合并命令/显示数据，缩减帧数。合并传输必须先在 CY63300 上做小块验证。

## 2. CY63300 当前阻断状态

V8.5 已把地址设为 `0x3C`、打开 I2C_EN，并把 `0x00` 和 `0xAF` 写进 TX FIFO。结果：`FIFO_STA=0x204`（TX_NUM=2）、`I2C_STA=0x01`（WORK=1、DATA=0）、`RAW_INTR_STA=0`。一次 STOP 请求后仍未完成；V8.5C 只读复核确认状态不变。没有证据证明地址或数据曾从 Pad8/Pad9 发出，也没有 ACK/STOP 波形。

**禁止从这个状态直接继续装 FIFO 或重发帧。** 首先要退出未完成状态并验证控制器回到 idle。数字设计说明给出 `PERI_RST[5]` 是 I²C 软复位；它会丢弃 I²C 控制器/FIFO 当前状态，且会清除该模块配置，因此只能作为单独、有前置读回和后验读回的恢复步骤。复位不能替代总线波形验证。

## 3. 推荐执行阶段

### H0：恢复到可测试的空闲状态

1. V8.6 已完成新阶段的只读前置核验，并确认 `PERI_CLKEN=0x21`、`PERI_RST=0`、`MODULE_CTRL=0x0F`、`FIFO_STA=0x204`、`I2CM_CTRL=2`、`I2C_STA=1`、`RAW=0`、Pad8/9 输入高。
2. V8.6 对 `PERI_RST[5]` 执行一次 `0→1→0`。置位读回 `0x20`，但清零后仍读 `0x20`；I²C 配置寄存器随后读 0，控制器仍在复位。**不要重跑该脚本或继续写 I²C 寄存器。**
3. V4.9 历史阶段也记录了相同的复位释放失败。先由供应方确认流片版释放方法；若需要整板掉电再上电，由用户实际操作。之后新建只读阶段确认 `PERI_RST=0`、FIFO 空和 master idle，再继续 H1。

### H1：按 ARM 顺序重新初始化 CY63300 I²C 控制器

1. 保持现有 GPIOB Pad8/Pad9 AF3、开漏和释放高配置；读回两线高。
2. 确认 I²C 时钟 bit5 开、复位释放；确认 DIV0/DIV1、HOLD、MODE=Master、MCTR=STOP=0。
3. 在 I2C_EN=0 时启用 TX/RX FIFO；核实 FIFO 空。
4. 写 ADDR=`0x3C` 并读回，再置 I2C_EN。

上述顺序与 ARM 参考工程“MasterInit → SetAddr → Enable → 写 TX FIFO”的次序一致。V8.5 已验证地址与使能寄存器可读回，但没有验证主机传输。

### H2：单帧、单变量验证 OLED 命令

1. 示波器地夹接 CY63300 GND；CH1 接 Pad8/SCL，CH2 接 Pad9/SDA。触发 START，观察地址和 ACK 时钟位。
2. 先送 OLED 的 `0xAF` 命令帧：地址 `0x3C+W`，TX FIFO 内容为控制字 `0x00` 与命令 `0xAF`，STOP=0 起步，最后只请求一次 STOP。
3. 调试实现要逐个确认 TX_NUM 减少、I2CM_DATA/WORK 状态推进、RAW_NACK 未置位，最后 TX FIFO 空、I2CM_WORK=0、STOP 标志出现；示波器同时应看到 START、地址 ACK、控制字 ACK、命令 ACK 和 STOP。
4. 若首字节仍不从 FIFO 消费，或工作态卡住，立即请求一次停止/释放操作并结束该阶段；不要加更多 FIFO 字、改地址或反复启用。记录波形和所有状态。

### H3：发送初始化命令

仅在 H2 单帧完整通过后执行。先按 STM32 `OLED_Init()` 的 23 字节命令/参数顺序初始化。若使用分帧方式，命令帧按 `0x00 + command`，参数帧也按 `0x00 + parameter`，与本地例程一致；逐帧检查 ACK/STOP。首轮跳过 `OLED_Clear()` 的 1024 个独立数据帧，以减少事务数量；之后 Hello 写入会覆盖文字所在的 40 列、上下两页。

SSD1306 Rev 1.1 的 I²C 数据格式允许 Co=0 的控制字后连续跟随多个同类型字节，因此可将 23 个初始化命令/参数合并为一帧：`地址+W, 0x00, 23 个命令/参数字节, STOP`。但先证明 CY63300 可以稳定处理单字节/多字节 FIFO，再用此优化；若硬件控制器无法连续供数，退回逐命令帧，不跳过 ACK 检查。

### H4：显示 Hello

1. 设置 page 0、column 0。STM32 字符绘制逻辑是：`H/e/l/l/o` 的字模各取 8 个上半部字节，page 0 共 40 字节。
2. 设置 page 1、column 0；每个字模取后 8 个下半部字节，page 1 共 40 字节。
3. 采用 SSD1306 允许的同类型连续数据传输：每页一帧 `地址+W, 0x40, 40 个显示数据字节, STOP`。仍先分小块验证 FIFO 消费和指针递增，确认后再一次发满 40 字节。
4. 最终通过条件：OLED 可见 `Hello`，SDA/SCL 有完整波形且每个字节均 ACK，控制器 FIFO 为空、I2CM_WORK=0、STOP 已完成；只读寄存器读回或 OLED 单纯亮屏不单独算通过。

## 4. 风险和停止条件

- H0 会丢弃当前 FIFO 内容并清掉 I²C 寄存器配置，但不涉及 GPIO、SYSCTRL 时钟门控、Flash/NVR 或 OLED GDDRAM；复位脉冲结束后必须重配控制器。
- OLED 命令改变其易失配置；显示数据改写 OLED GDDRAM。都不改 CY63300 非易失存储。
- 任一地址 NACK、控制字/数据 NACK、TX FIFO 不前进、STOP 超时、线路被拉低或寄存器读回异常：停止本阶段，不自动重试、不切换到 0x3D、不追加复位或断电。
- 当前复位位保持为 1；解除方式未确认前不能进入 H1–H4。

## 5. 依据

- STM32 工程文件与具体函数见上文；用户确认其 OLED 模块本身可用。
- 模块资料 `中景园电子0.96寸OLED使用文档新手必看V2.0.pdf`、4 针 I²C 原理图和结构图记录于 `09_OLED_SLAVE_PROFILE.md`。
- SSD1306 控制器原厂 Rev 1.1 资料（公开 PDF 镜像）：[SSD1306 datasheet, section 8.1.5](https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf)。I²C 控制字 Co=0、D/C# 和连续数据格式参见 8.1.5.1–8.1.5.2。
- CY63300 数字设计说明约第 23–25 页定义 `PERI_RST[5]` 为 I²C soft reset；I²C `MCTR.STOP` 只在 TX FIFO 空时完成 STOP。V8.5 实物日志与当前状态见 `10_V85_OLED_FIRST_FRAME_RESULT.md`。

## 当前执行边界

H0 已在 `BBX_V86_I2C_STUCK_FIFO_RECOVERY_01` 执行，原始日志和结果见 `12_V86_I2C_RESET_RECOVERY_RESULT.md`。解除复位失败，因此 H1–H4 暂停；没有继续写 FIFO、发送 START 或初始化 OLED。
