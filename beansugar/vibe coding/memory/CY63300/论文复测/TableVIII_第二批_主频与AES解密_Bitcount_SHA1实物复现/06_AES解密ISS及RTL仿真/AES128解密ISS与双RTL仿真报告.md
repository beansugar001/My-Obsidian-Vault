# AES-128 解密 ISS 与双参考 RTL 仿真验证报告

- **正式上板候选**：`aes128_dec_revC_r140_s16384.bin`（精确 **1,536 B**，主 Flash 第 0~2 页，SHA-256 = `bfaf440c17bfd3004abdbb41a0ca2d72128965a9eb268be13f2c62fc3506036d`，`all_ok = True`）
- **ISS 全规模（16 KiB × 140 轮 × 3 基址）**：`0x0 / 0x80000 / 0x100000` 全部 PASS，全量 16,384 B 输出 SHA-256 = `7929c6664c91e6821abfe0e9fdbea6a5d4bd08dbcc7ac88a41a8a1e347afd6b8` 逐字节一致；二进制内核 140 轮往返恢复 `AES14/b0.bin` PASS。
- **双参考 RTL 回归（`tinyriscv_std` + `fanglongrui_tag`）**：**12/12 PASS**（128 B × 3 基址 + 128 B r2/r3 线性校验 + 全量 16 KiB r1 逐字节 SHA-256 核对），16 KiB 单轮 `1,270,789` 周期，140 轮精确线性外推 **`177,910,321` 周期（`77.562745 cyc/B`）**，与 AES-128 加密（`177,910,321`）相差 `0` 周期。
