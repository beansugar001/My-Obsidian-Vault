# CY63300 Table VIII 统一实物性能实验标准操作流程（SOP v1.0）

- **适用范围**：CY63300 物理样片（载板 `CJPCBT021-G`，晶圆品号 `A81000A00069`）Table VIII 全部 18 项基准程序（CRC32 与 AES-128 已验证，可直接复用于剩余 16 项，**严禁自动启动未授权的剩余 16 项实物烧录**）。
- **核心技术底座**：**RevC 三基址自洽停泊固件规范** + **零 `resumereq` 底层 Raw-DMI SBA 单会话全链路采样（`raw_sba_sampler_v2.py`）** + **STM32 独立只读连续监测（`stm32_resilient_monitor.py`）** + **无条件 65,536 B V2C 全片恢复**。

---

## 一、14 步标准闭环检查清单（适用于后续剩余 16 项）

| 阶段 | 步骤 | 必达门禁条件与自动化工具 |
|---|---|---|
| **离线门禁** | 1. 固件容量与静态规则检查 | 1–3 页对齐（512 / 1024 / 1536 B），首字 `0x00000497 (auipc s1,0)`，0 条子字访存（`sb/sh/lb/lh/lbu/lhu`），0 `tp`，0 `mcycle`，0 `0xFFFFFFFF`，末尾 16 B 固定 `jal ra,park` + `3×0x0000006F`。工具：`table8_unified_runner.py check-image` |
| **离线门禁** | 2. 独立软件参考结果生成 | 用独立 Python / C 参考实现计算完整输出（整段输出文件或校验和）并锁定 SHA-256 |
| **离线门禁** | 3. 完整工作负载 ISS 验证 | 按论文完整轮数与数据规模在 `0x00000000 / 0x00080000 / 0x00100000` 三基址全量跑通 + 滑入 `+4/+8`、回跳 `ra`、二次重入扰动验证 |
| **离线门禁** | 4. 双参考 RTL 回归验证 | 同一 `.hex` 在 `tinyriscv-master/rtl` 与 `Repo_Fanglongrui/rtl` 上执行三基址及代表性轮数回归，校验完整输出、邮箱字、零 `RTL_HIT_FF`、停泊后 120 拍零写入 |
| **实物预检** | 5. 硬件状态与新全片 Flash 备份 | 确认 0 残留 DAPLink OpenOCD/GDB 进程、0 `restore_pending.json`、不触碰并行的 Vivado 进程；全新备份 65,536 B Flash，核对 V2C SHA-256（`08e4c87c...4098a`）与运行时基线；多页镜像另核对目标空白页全为 `0xFF`；执行 STM32 只读预检 |
| **实物预检** | 6. 候选固件 SHA-256 二次核验 | 确认待烧录文件 SHA-256 与离线门禁锁定值逐字节一致 |
| **烧录授权** | 7. 单轮独立烧录授权 | 向人工明确汇报固件大小、涉及 Flash 页号、预检哈希与恢复方案，**必须取得本轮独立明确授权**（历史授权不自动延续） |
| **实物写入** | 8. 隔离烧录与 64 KiB 全片核验 | 仅擦写已授权页（不触碰 NVR/OTP 及其他页），独立读回完整 65,536 B 逐字节比对 `candidate + orig[len:]` |
| **外部观测** | 9. 启动 STM32 独立连续采样 | 烧录校验通过后、人工拔线前启动 `stm32_resilient_monitor.py`，确认 `LIVE SAMPLING ACTIVE` |
| **人工操作** | 10. 干净人工冷启动 | 保持 STM32/ST-Link/杜邦线不动 → 拔掉 CY63300 Type-C 与 DAPLink USB 断电 ≥5 s → 仅插回 Type-C 并按**实测裸机默认主频 ~1.08 MHz**（非论文 16 MHz）估算等待时间：`≥ (预计总周期 / 1,000,000) × 1.4 s`（例如 CRC32 71.7M 拍需 ~66 s，建议等 ≥90 s；AES-128 177.9M 拍需 ~164.4 s，建议等 ≥240 s）→ 最后轻插回 DAPLink USB 并人工确认 |
| **正式采样** | 11. 零 `resumereq` 单会话双读 | 运行 `raw_sba_sampler_v2.py`：不创建 RISC-V target、不跑 `riscv013_examine`、仅写 1 次 `DMCONTROL=0x80000001`、单暂停窗口双读邮箱（`mailbox_a == mailbox_b`）+ 回读启动页/镜像 + 回读完整输出区；全程保持 STM32 连续记录直至 OpenOCD 退出后 ≥2.5 s 再停 STM32 |
| **严格验收** | 12. 10 项条件逐项判 PASS/FAIL/UNKNOWN | 必须同时满足：`magic == mirror_magic`、`entry` 有效、`boot_seq == result_seq`、`stage == 4`、`rounds_done == target`、完整输出/校验和一致、`delta_ok`、`dual_read_match`、`dmi_audit.zero_resumereq_verified == true`、STM32 覆盖与局限声明完整 |
| **性能统计** | 13. 口径一致性能复算 | 输出总字节/样本数、总周期、单位周期、16 MHz 折算吞吐（区分 MB/s 与 MiB/s，明示非外部实测主频）、相对论文误差、历史差值与 RTL 差值（CSV + JSON） |
| **恢复归档** | 14. 无条件恢复 V2C 与自动归档 | 先擦除第 1..N 页回 `0xFF`（如使用多页），再恢复第 0 页 V2C，独立全片 65,536 B 比对（SHA-256=`08e4c87c...4098a`）并重测 2/2 V2C 运行时基线；将全部源码、脚本、ELF/反汇编/BIN、仿真日志、Flash 备份、单会话调试日志、STM32 CSV、邮箱 BIN、完整输出 BIN、统计 CSV/JSON 与 SHA-256 清单归档至独立时间戳目录 |

---

## 二、复用脚本与配置模板清单
- [raw_sba_sampler_v2.py](raw_sba_sampler_v2.py)：零 `resumereq` 底层 Raw-DMI SBA 单会话全链路追踪与自动 DMI 审计模块；
- [stm32_monitor_v2.py](stm32_monitor_v2.py)：STM32 只读 GPIO 监测与事件时间轴覆盖/间隔/缺失区间统计分析器；
- [stm32_resilient_monitor.py](stm32_resilient_monitor.py)：支持 ST-Link 瞬时断触自动重连与分段合并的连续监测守护脚本；
- [table8_unified_runner.py](table8_unified_runner.py)：Table VIII 统一 RevC 静态固件门禁与标准邮箱解码器；
- [table8_experiment_template.json](table8_experiment_template.json)：后续 16 项基准实验统一配置模板。
