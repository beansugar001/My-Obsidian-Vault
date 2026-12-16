# 第三批蓝色底板外部采样说明

- 本轮（2026-12-16）CY63300 点胶板安装于蓝色底板（主板 Type-C + DAPLink JTAG），现场未接入 ST-Link 与 STM32F103。
- 三轮实物采样（ADPCM、Stringsearch、Blowfish）均复用前两批严格验证通过的**零 `resumereq` Raw-DMI SBA 单会话采样器（`raw_sba_sampler_v2.py`）**，并经完整 DMI 操作审计确认 `resumereq_count = 0`、`dmactive_zero_count = 0`、`ndmreset_count = 0`、`dpc_write_count = 0`、`boot_seq == result_seq`、`stage = 4`、`park_addr == raw_ra`、邮箱双读逐字节一致。
- 实测主频换算统一引用 Batch 2（2026-12-15）同芯片 STM32 外部独立实测的裸机 `cycle` 频率 `1,082,649.80 Hz ± 108.8 Hz`，并同时报告按论文 `16 MHz` 折算的理论吞吐率（明确区分，不混淆）。
