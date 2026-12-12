# 历史结果与原始开源脚本全面复核记录

## 1. 论文原文关键摘录核对（`D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf`）
- **Table XII（第 13 页原文逐字核对）**：
  - `64` 项：Lookup=`3.8`, 50%=`10.0`, 75%=`10.8`, 90%=`12.4`, 99%=`15.6`（单位：处理器时钟周期）
  - `128` 项：Lookup=`4.0`, 50%=`10.1`, 75%=`11.0`, 90%=`13.0`, 99%=`17.8`
  - `256` 项：Lookup=`4.2`, 50%=`10.3`, 75%=`11.4`, 90%=`14.0`, 99%=`20.6`
  - `512` 项：Lookup=`4.5`, 50%=`10.7`, 75%=`12.2`, 90%=`15.8`, 99%=`24.9`
- **Table XII Notes（第 13 页原文）**：
  > "Lookup latency is measured using the same 64-object working set and address sequence for all HAT capacities. The 50%–99% columns report average halloc latency at the corresponding live-entry occupancy levels. The 99% results do not represent a fully exhausted HAT."
- **Section VI-G（第 12 页原文）**：
  - 4-bit 标签、8 项 MetaCache、8 项隔离队列在四种容量间保持一致；
  - 满表无可用槽时设计为拒绝分配而不覆盖存活元数据，满表失败行为不单独作为满容量延迟指标列出；
  - 原文 Section IV（第 5 页 Eq. 4）：`"For the current configurations, the lower log2(N) bits of the object identifier select a slot in an N-entry HAT."`（即论文设计的 HAT 查找按 `PID[log2(N)-1:0]` 直接索引，而开源 `mcu_memory_security.v` 中 `OP_VALIDATE_PTR` 实际为逐项线性扫描！）。

## 2. 原始开源脚本核查（`Repo_Fanglongrui/sehtag_experiment_starter/`）
1. **`stress/hat_exhaustion.c`（L1–69）**：
   - **缺失 99% 档**：仅定义 `levels[4] = {50, 75, 90, 100}`（L33），根本未测论文 Table XII 的 `99%` 档！
   - **统计口径错误（累计填充代替单次分配）**：`measure_fill_to()`（L19–29）从 `begin_occ` 连续分配直到达到 `target`，返回整个填充区间的总周期差并除以该段分配数，测的是**跨占用率区间的累计填充均摊耗时**，而非论文要求的“处于目标存活占用率下的单次 `halloc` 延迟”。
   - **占用率读取无效**：`read_hat_occupancy()` 读取 `CSR 0x7C7`，但 `rtl/core/csr_reg.v` 根本未实现 `0x7C0–0x7CC` 性能计数器 CSR（始终返回 0）。
   - **空桩与不可汇编问题**：默认链接 `common/platform_stub.c`（`sehtag_halloc` 直接 `return 0`），循环在第 0 次即 `break`；开启 `SEHTAG_NATIVE=1` 时 GCC 8.3.0 报 `Error: unrecognized opcode 'halloc'`，无法生成真实机器码。
   - **失败后统计失真**：`if (!p) break;` 在第 1 次失败即退出，若 0 次成功则 `done == 0` 仅通过保护返回 `0`，无法真实反映满表或高占用状态。
2. **`stress/adversarial_alloc.c`**：同样依赖不存在的 `halloc/hfree` 汇编助记符与 `0x7C0–0x7CC` CSR，无法在开源 RTL 或 CY63300 上原生执行。
3. **`microbench/instruction_latency.c` & `common/perf_counter.h`**：使用 `mcycle (0xB00)` / `minstret (0xB02)`（原仓 `csr_reg.v` 仅支持只读 `cycle 0xC00`/`cycleh 0xC80`，不支持 `0xB00/0xB02`）。
4. **`configs/experiment_matrix.csv`（L9–12）**：
   - 仅列出元数据行 `run_id = 020..023`（`hat_entries = 64/128/256/512`，`trace_mode = occupancy_sweep`，`iterations = 100000`，`seed = 1`，`platform = rtl+synthesis`），仓库内**没有任何脚本读取并执行这些 `occupancy_sweep` 配置**！
5. **`rtl/core/tinyriscv.v`（L1272–1276）**：顶层 `hat_enable` 写死为 `1'b0`，公开版 CPU 流水线未真实接入 HAT 指令。
6. **`rtl/core/memory_security_instruction_handler.v`（L158–195）**：原版在 `WAIT_RESULT` 不拉低 `security_enable_o`（导致幽灵二次触发）且不响应 `security_error_i`（出错即永久死锁）。本轮复用 Table X 第二轮已独立复核通过的 `Rev3 + Rev4` 修订作为 V3 基础，同时完整保留原版 V0 对照。

## 3. 历史测试记录核对
- `s4_tb_new_hat_char_sim.log`（2026-12-08）与本轮 Phase 1 `a1_orig_alloc40.log` 100% 一致：
  - 第 1/8/16/24/32 次分配分别为 `3 / 10 / 18 / 26 / 34` 周期；
  - 第 33 次返回 `ERR_POOL_EXHAUSTED (0x3)`，最高存活占用率仅 `32/256 = 12.5%`。
- Table X 第二轮独立复核（2026-12-12 `TableX_隔离队列与内存重用复现/独立复核/复核说明.md`）：确认 Rev3+4 修复了提前重用、FIFO 淘汰位图释放、重分配清缓存及封装死锁，且 16 B 与 64 B 对象大小不影响 HAT 周期数；同时提醒本轮必须严格校验代际与 UAF/GEN_MISMATCH 不发生回归。
