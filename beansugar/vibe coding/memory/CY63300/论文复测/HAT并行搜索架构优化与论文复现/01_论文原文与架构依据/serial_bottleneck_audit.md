# CY63300 / SEHTAG 论文原文架构依据与串行瓶颈审计表

- **论文原文**：`D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf`（Section IV, V, VI-B, VI-F, VI-G；Table IV, X, XI, XII）
- **只读原始仓库**：`D:\project\RISCV-63300\三方测试\Repo_Fanglongrui`（HEAD `189fff578a44`）
- **本地 EDA / 仿真工具实测**：
  - 仿真器：`Icarus Verilog 12.0`（`D:\project\tools\iverilog-msys2-v12\ucrt64\bin\`）；本机无 Verilator。
  - 交叉编译器：`xPack riscv-none-embed-gcc 8.3.0`（`-march=rv32im -mabi=ilp32 -O2`）。
  - FPGA 综合与静态时序工具：**Intel/Altera Quartus II 64-Bit 13.1.0 Build 162**（`quartus_map`, `quartus_fit`, `quartus_sta`，含 **Cyclone V 28nm** 器件库，与论文 Xilinx Vivado 2022.2 Zynq-7020 28nm 同工艺代；报告中严格标注跨厂商口径差异）。

## 一、论文原表核对（逐字核对 PDF 原文，修正口头引用偏差）

### 1. Table XI（全核 FPGA 资源，Vivado 2022.2 / Zynq-7020 / 100 MHz）
| HAT 容量 | 论文 LUT | 论文 FF | 论文估算功耗 (W) | 相对上一档 ΔLUT | 相对上一档 ΔFF | 折合每项增量 |
|---:|---:|---:|---:|---:|---:|---|
| 64 | 4,514 | 2,623 | 0.164 | — | — | 基线（含 4-bit 标签 + 8 项 MetaCache + 8 项隔离队列） |
| 128 | **4,683** | **2,780** | **0.169** | +169 | +157 | ~2.64 LUT/项, ~2.45 FF/项 |
| 256 | 5,004 | 3,075 | 0.177 | +321 | +295 | ~2.51 LUT/项, ~2.30 FF/项 |
| 512 | 5,631 | 3,657 | 0.194 | +627 | +582 | ~2.45 LUT/项, ~2.27 FF/项 |

> 核对注：PDF 原文第 14 页 128 项为 `4683 LUT / 2780 FF / 0.169 W`（而非 `4623 / 2880 / 0.167 W`），本实验统一以 PDF 原文为准。且每新增 1 个 HAT 表项仅增加 ~2.3 个 FF（而原仓寄存器数组 `hat_table[57:0] + magic[7:0] + alloc_cnt[15:0] + free_cnt[15:0]` 高达 `98 FF/项`），表明论文 FPGA 实现将 HAT 主体存入 BRAM/分布式 RAM，仅将少量控制位/位图放在触发器中。

### 2. Table XII（Lookup 与 50%–99% 分配延迟，cycles）
| HAT 容量 | Lookup | 50% | 75% | 90% | 99% |
|---:|---:|---:|---:|---:|---:|
| 64 | 3.8 | 10.0 | 10.8 | 12.4 | 15.6 |
| 128 | 4.0 | 10.1 | 11.0 | 13.0 | 17.8 |
| 256 | 4.2 | 10.3 | 11.4 | 14.0 | 20.6 |
| 512 | 4.5 | 10.7 | 12.2 | 15.8 | 24.9 |

### 3. Table IV 重点五项与 Table X 三阶段（cycles/op）
- **Table IV**：`halloc/free-pool = 11.2 (BASE 7.0, Sec 3.0)`、`halloc/q-reuse = 9.3 (BASE 6.5, Sec 2.0)`、`halloc/HAT near-full = 18.5 (BASE 7.1, Sec 10.2)`、`hfree/normal = 9.8 (BASE 5.4, Sec 3.2)`、`hfree/double-free = 7.5 (Sec 2.5)`。
- **Table X**：Stage A（释放 A0–A7）`9.6 / P99=10 / Max=11`；Stage B（释放 A8 淘汰 A0）`11.2 / P99=12 / Max=13`；Stage C（首次重用 A0）`8.4 / P99=9 / Max=10`。

---

## 二、现有 RTL 串行瓶颈与硬件并行度审计表

> 严格区分「跨周期串行状态机」「单周期组合 `for`（综合为并行比较器/优先链）」「寄存器阵列」与「BRAM/分布式存储」，绝不把 Verilog `for` 循环简单等同于串行。

| 编号 | 模块 | 文件 | 行号 | 当前实现方式 | 实际周期 (T1 模块 / T5 整核) | 是否真串行 | 优化方案 | 论文依据 |
|---:|---|---|---|---|---:|:---:|---|---|
| B1 | HAT 空闲槽搜索 (`halloc`) | `mcu_memory_security.v` (V0 / V1) | V0 L289–303 / V1 L251–265 | `SEARCH` 状态每拍 `search_index <= search_index + 1` 逐项检查 1 槽 | `k+3` 拍 / 整核 `k+8` 拍（99% 达 **261 拍**） | **是（跨周期真串行）** | V2 分组并行（2–64 路）、V3 全并行树形优先编码、**V4 双层分级位图**、V5 空闲链表 | Sec. IV-B & Fig. 3 Free Pool Bitmap；Table IV/XII 近满 18.5–24.9 拍 |
| B2 | 内存池空闲块搜索 (`halloc`) | `mcu_memory_security.v` | V0 L489–499 / V1 L422–433 | `find_free_pool_block()` 单周期组合 `for` 扫描 256/512 位位图 | 1 拍内完成（嵌入 `ALLOCATE`） | **否（单周期长优先链，关键路径风险！）** | V4 同步改为分级位图/树形优先编码器，缩短关键路径、提升 Fmax | Fig. 3 Free Pool Bitmap；Table XI 100 MHz 时序收敛 |
| B3 | 释放对象定位 (`hfree`) | `mcu_memory_security.v` | V0 L372–419 / V1 L307–370 | `FREE` 状态每拍 `search_index + 1` 逐项比较基址 | `idx+2` 拍 / 整核 `idx+7` 拍（512 项最坏 514 拍） | **是（跨周期真串行）** | **V6 分组并行地址匹配（4–64 路/全并行）** 或 **V7 对象 ID 直接索引** | Table IV `hfree/normal = 9.8`；Table X A0–A7 `9.6` |
| B4 | 隔离队列淘汰定位 (`hfree` 满队) | `mcu_memory_security.v` (V1) | V1 L333–339 | `for (i=0; i<HAT_ENTRIES; i++)` 单周期全表地址比较 + 除法 `/ POOL_BLOCK_SIZE` | 1 拍内完成（嵌入 `FREE`） | **否（单周期全表比较器+除法，面积/时序代价大！）** | 在隔离队列中随地址同步保存 `slot_idx[HAT_IDX_W-1:0]`，淘汰时直接 O(1) 索引槽位与位图 | Sec. V-B 8 项 FIFO 隔离队列；消除全表比较器与整数除法 |
| B5 | 地址查询 (`VALIDATE` / Lookup) | `mcu_memory_security.v` | V0 L435–465 / V1 L383–406 | `VALIDATE` 状态每拍逐项做区间比较 `[base, base+size)` | `idx+2` 拍（64 对象均匀均值 `32.98` 拍） | **是（跨周期真串行）** | **V6 并行地址匹配**、**V7 MetaIndex 直接索引** + **真实 8 项 LRU MetaCache** | Table XII Lookup `3.8–4.5` 拍；Eq. 4 MetaIndex |
| B6 | 对象 ID 直接读取 | `tinyriscv.v` + `u_hat` | Table IV `tinyriscv.v` L1478–1502 | 组合 `always @(*)` 遍历 `HAT_ENTRIES` 做区间匹配 | 组合 0 拍（但综合出 `N` 个 32-bit 比较器） | **否（单周期全并行 CAM，512 项面积爆炸！）** | **V7 Direct OID**：寄存器附带 `slot_id`，直接 `hat_table[oid]` 索引，仅需 1 个 1-of-N 多路选择器 | Sec. IV-B `MetaIndex` / versioned PID 直接索引 |
| B7 | HAT 状态写入与位图更新 | `mcu_memory_security.v` | V1 L271–298, L323–350 | 单拍同步寄存器写 | 1 拍 | **否（已最优）** | 保持单拍原子更新，并同步维护 `avail_bitmap` 与二级 `group_avail` 一致 | Sec. IV-B 原子生命周期更新 |
| B8 | MetaCache 查询与回填 | `metacache_t4.v` | Table IV L69–205 | 8 项组合 CAM 命中（0 停顿）+ 3 拍真实硬件回填 FSM | 命中 0 停顿 / 未命中 3 停顿 | **已并行命中（符合论文 Eq. 10）** | 保留并复用；接入 V7/V8 时由真实 HAT 响应驱动回填 | Sec. V-D Eq. 10；Table IV `2.0/5.0` 已复现 |
| B9 | 安全指令封装器 | `memory_security_instruction_handler.v` (Rev4) | Table X `rev4.v` | `DECODE -> EXEC -> WAIT -> WRITEBACK` 4 态串行握手 | 固定额外 **`+4` 拍** | **是（固定封装开销）** | 单变量严格保留 `WRAP` 与 `DIRECT` 双对照，量化封装 4 拍贡献 | 历史 Table X/IV 已实证封装固定贡献 `+4` 拍 |
| B10 | CPU 取指/总线仲裁 | `rib.v` + `tinyriscv.v` | `rib.v` L127–129 | 每次数据访存/LDMeta 占总线 1 拍 `rib_hold_flag_o` | 普通 `LW/SW = 2.0` 拍 | **正常单口总线行为** | 保留原仓未改动 `rib.v`，确保 BASE 与 SEHTAG 绝对同口径 | Table IV `BASE LW/SW = 2.0` 已精确复现 |
