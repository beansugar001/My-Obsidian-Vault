# Notes: CY63300 I²C/OLED next phase

## Sources to audit
- `D:\project\63300` ARM source and test logs, including company `CY63300.c` / `I2CTest()` and tester records.
- `D:\project\RISCV-63300\数字设计文档.pdf`, extracted text and V60/V31 references.
- `D:\BaiduNetdiskDownload\STM32入门教程资料\模块资料\8-OLED显示屏` module PDF/examples.
- `D:\project\stm32\4-1oled` known-working STM32 application.
- Existing project reports V86/V88/V90-V119 and immutable markers/logs.

## Findings
(to be filled with paths, lines/pages, hashes, and evidence class)

## Offline test results
(to be filled)

## Hardware results
(to be filled; do not infer waveform/ACK from register readback)

V120 18:33 CST: OLED command probe left TX_NUM=1/WORK=1; STOP did not clear FIFO. New stage BBX_I2C_ARM_ONE_BYTE_RECOVERY_20261110_01 confirmed same stuck state, then attempted PERI_RST[5] assert/release once. Reset readback remained 0x20 after release. Stage stopped before writing any FIFO data (fifo_data_writes=0). Historical V86 also failed to release PERI_RST this way. Require a fresh physical power cycle and read-only idle gate before further I2C setup.
