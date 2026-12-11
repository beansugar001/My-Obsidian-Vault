# Notes: ARM I²C flow vs V8.7 stall

## Sources reviewed

- RISC-V design manual: `D:\project\RISCV-63300\数字设计文档.pdf`; I²C register pages PDF 117–120, extracted in `manual_extracts.md`. The contents list “I2C FeedBack DELAY” as an unresolved bookmark; the available extraction does not provide the actual delay procedure.
- ARM polling-master sample: `D:\project\63300\CY63300_测试样例\IIC_Master.c`.
- ARM I²C library: `D:\project\63300\63300材料\cod\CY63300_SecureFw_cs_common_chip\DRIVER_LIB\src\cj32l01xx_i2c.c` and matching header.
- STM32 OLED code: `D:\project\stm32\4-1oled\Hardware\OLED.c`.
- RISC-V behavioral model: `D:\project\RISCV-63300\恢复jtag后\cy63300_v31_i2c\rtl\i2c_behavioral_mmio.v`; it explicitly labels itself a mock, not silicon I²C RTL.
- Real-chip V8.7 result: `16_V87_ONE_PIXEL_FAILFAST_RESULT.md` and its run logs.

## ARM sources are not one identical recipe

1. `IIC_Master.c` is the relevant polling-master test. It configures Pad8/PB2 and Pad9/PB3, open-drain/AF3, 7-bit address mode, `HOLD=5`, and high/low divisor inputs of 1000. `I2C_MasterInit()` writes each input minus one, so raw DIV0/DIV1 become `0x3E7`. At nominal PCLK=16 MHz, the manual formula estimates about 8 kHz SCL; actual PCLK has not been established here.
2. The same sample uses address `0x50`, enables the controller, clears STOP/NACK/arbitration/address-error flags, and sends one test byte (`0xA5`, later `0x5A`). Its CPU tight-polls WORK/DATA/FIFO; it requires that DATA was observed and TX FIFO count reached zero before generating STOP and waiting for idle.
3. The separate ARM library demo in `cj32l01xx_i2c.c` uses different divider values (`0x10`/`0x24`) and selects 10-bit addressing. Do not conflate it with the 7-bit polling sample, and do not copy its ARM reset-bit definition to the RISC-V target.
4. SSD1306 command frames use control byte `0x00` followed by a command; data frames use `0x40` followed by data, within one START/STOP transaction. The generic `0xA5`/`0x5A` diagnostic byte is not a display command.

## Why V8.7 did not reproduce the ARM polling flow

- It retained RISC-V reset DIV values `0x20/0x30`, not the ARM polling sample's `0x3E7/0x3E7`.
- It used PC-side SBA polling at millisecond intervals, not the ARM sample's CPU tight loop. This cannot reliably observe transient DATA state.
- It attempted only the OLED control byte `0x00`; it timed out before sending `0xAE`, so there was no complete OLED frame.
- It was a JTAG-driven register sequence, not an ARM C binary (ARM code cannot run as-is on the RISC-V target).

## Evidence boundaries

- **Manual:** register map/defaults, divider formula, STOP/FIFO/status semantics, Pad8/9 mux. The available text does not fully specify START or feedback-delay sequencing.
- **ARM source:** software ordering and polling policy; it does not prove the RISC-V silicon implements the same details.
- **Behavioral RTL:** `i2c_behavioral_mmio.v` deliberately uses a test dialect that starts after two FIFO writes and says real FIFO/START semantics must be checked against actual IP RTL. It cannot explain the one-byte silicon stall.
- **Silicon:** V8.7 logged TX_NUM=1, WORK=1, DATA=0, RAW=0. No pin-level START/ACK capture was made. The user has replugged afterward, but the post-replug idle state has not yet been sampled.
