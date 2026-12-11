# 《SEHTAG》论文除 Table VIII（MiBench）外全部实验代码、脚本与 RTL 纯软件独立可靠性审计报告

- **审计对象仓库**：`D:\project\RISCV-63300\三方测试\Repo_Fanglongrui`（全程只读，`git status --porcelain` 输出为空，未修改任何原始文件）
- **对比目标芯片**：CY63300 真实流片样片（64 KB Flash + 64 KB SRAM，无 PLM、无 HAT、无 4-bit 扩展标签，AHB 桥 `HSIZE` 写死 32-bit WORD，不支持 `sb`/`sh` 子字写）
- **审计工具链**：
  - RISC-V 交叉编译器：`riscv-none-embed-gcc 8.3.0`（`D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\`）
  - 宿主机 C 编译器：`gcc`（MinGW-W64 i686-ucrt 15.2.0）
  - Verilog 仿真器：`iverilog` / `vvp`（`D:\project\tools\iverilog-msys2-v12\ucrt64\bin\`）
  - 全部编译产物与仿真日志隔离保存在 `D:\project\RISCV-63300\_analysis\codex_paper_audit\`，硬件调用次数 = `0`

---

## 一、论文实验逐项可靠性总判定表

| 论文表/图 | 代码完整性 | 能否编译/仿真 | 与 RTL/论文一致性 | 关键问题 | 最终可靠性评级 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Table IV**（指令级延迟） | 仅占位模板（`sehtag_experiment_starter/microbench/instruction_latency.c`） | **编译/链接均失败**（`SEHTAG_NATIVE=1` 汇编报错；默认缺 `-lgcc` 报 `__umoddi3/__udivdi3`；加 `-lgcc` 仅链接空壳 stub 且空指针解引用） | **严重不一致** | ① `sehtag_instr.h` 使用 GCC 不识别的虚构助记符 `halloc/hfree/LDMeta/setsl/setrust`；② `csr_reg.v` **无** `mcycle(0xB00)`、`minstret(0xB02)` 及全部 13 个 `0x7C0–0x7CC` 计数器；③ `tinyriscv.v` 将 `u_hat` 写死禁用 | **不可复现 / 空壳骨架（极低）** |
| **Table V / VI / XI / XIII**（FPGA 资源、主频、容量扫描） | 仅有 TCL/Python 骨架脚本，**无 `.xpr`、无 `.rpt`、无任何实测结果 CSV** | **无法运行**（`vivado_sweep.tcl` 打开不存在的 `sehtag.xpr`；`check_consistency.py` 无参 `IndexError`，跑配置表 20 行全 `FAIL`） | **完全背离 RTL 实现** | ① RTL 无 `TAG_WIDTH/HAT_ENTRIES/METACACHE_ENTRIES` 可综合参数（仅写死宏或不存在）；② `tinyriscv.v:1272-1276` 写死 `hat_enable=1'b0`，综合将被常数传播优化掉；③ 6 项宣称微架构特性中 3 项完全不存在、2 项未贯通/语义矛盾、1 项被 32-bit 位图卡死在 32 对象 | **不可复现 / 与 RTL 矛盾（极低）** |
| **Table VII**（嵌入式传感器实时控制 + 6 项故障注入） | 仅 C 模板（`sensor_control.c`），**无任何 RTL 故障注入 TB** | **RV32IM 与 PC 宿主机均链接失败**（RV32IM `.bss` = 4.8 MB 溢出 256 KB RAM 超 4.54 MB；MinGW 因 ELF `weak` 符号无法链接） | **严重不一致** | ① 静态日志数组 `irq_log[100000]+packet_log[100000]` 占 **4.8 MB**（CY63300 SRAM 的 **75 倍**）；② 攻击场景 5/6 逻辑错配（Case 5 做越界读、Case 6 未调 `setrust/setsl`）；③ 宿主机仿真分支 `SEHTAG_HOST_EMULATION=1` 无条件返回 `1u`；④ 默认无定时器回调直接死循环 | **不可复现 / 逻辑失真（极低）** |
| **Fig. 6–7 & Table IX**（SPEC CINT2006 9 项 + MiBench 5 项代码体积与 `Instret`） | **严重缺项且为极简教学版**（SPEC 9 项缺 `gobmk`/`milc` 2 项；其余为 100–350 行微缩版） | **RV32IM 可编成 `spec.elf`；PC 可跑，但结果存在功能错误与 OOM** | **与论文数据相差 1–2 个数量级** | ① `spec.elf` 的 `data+bss=79,744 B > 64 KB`（不含 16 KB 栈），且含大量 `sb`/`sh`（如 `aes.o` 33 条 `sb`），**无法在 CY63300 运行**；② Table IX 5 项最小 ELF `.text` 仅为论文 BASE `.text` 的 `11%–60%`（如 `429.mcf` 实测 `3,212 B` vs 论文 `28,810 B`）；③ 实际动态指令数较论文 `Instret` 小 **12×–300×**；④ `sjeng` 输出 `total_moves=0`（开局只搜吃子）、`mcf` 输出 `total_cost=0`、`libquantum` `malloc` 超过 **12.58 MB** | **高度失真 / 无法对应论文数据（极低）** |
| **Table X / XII / XIV**（5 项压力测试：隔离队列、HAT 占用、MetaCache、ISR WCET、对抗分配） | 仅有 C 模板（`stress/*.c`），依赖未实现的自定义汇编与 `0x7C0–0x7CC` 计数器 | **默认与 `SEHTAG_NATIVE=1` 全部失败**；加 `-lgcc` 后 4 项仅链接空壳 stub，`wcet_isr` 因 `.bss=2.4 MB` 溢出 RAM 失败 | **与 RTL 状态机直接矛盾（经 `iverilog` 实证）** | ① `mcu_memory_security.v` 实测：`memory_pool_bitmap` 仅 32 bit，第 **33 次** `OP_HALLOC` 即报 `ERR_POOL_EXHAUSTED`（**12.5% 占用即耗尽**，且线性搜索已达 34 周期），**绝对不可能测出 Table XII 50%–99% 占用与 10.3–20.6 周期**；② 实测 `FREE` 后立即 `ALLOC` **直接复用同一隔离地址 `0x20000000`**（绕过深度 8 隔离队列），且再次释放该合法重分配对象**误报 `ERR_DOUBLE_FREE`**；③ `bnbcache.v` 写死 8 项轮询，无标签感知 LRU | **与 RTL 物理矛盾 / 不可复现（极低）** |
| **Section VI-I**（Juliet Test Suite 漏洞集评估） | **仓库中完全不存在**（全仓检索 `juliet` 及 CWE-121/122/124/126/127/415/416/476/690/761 均为 `0` 命中） | 无代码可测 | **完全缺失** | 仓库仅有一份无关的 558 行手工演示程序 `test/vuln_tests/vuln_tests.c`（7 个自写小用例），不含任何 SEHTAG 硬件指令或防护校验 | **完全缺失（零证据）** |
| **附：仓库 `test/vuln_tests/` & `test/main.c+scheme.c`** | 完整可独立编译 | RV32IM 与 PC 宿主机均可编译运行 | **与 SEHTAG 防护及 CY63300 均不兼容** | ① `vuln_tests` 零 SEHTAG 指令、演示堆为 3 槽静态数组、空指针测试默认跳过；`-O0` 下 `sb=37, sh=3`（`-O2` `sb=82`），链接脚本栈位于 `0x2001E000–0x20020000`（超出 CY63300 64 KB SRAM）；② `main.c+scheme.c` 是 SM3+布隆过滤器 IoT 协议演示，与 SEHTAG 无关，`sb=51, sh=2`，栈位于 `0x2001C000–0x20020000` | **辅助演示代码 / 不可上 CY63300** |
| **附：`rtl/tb/*.v`（11 个 RTL 仿真平台）** | 11 个文件，多为历史开发片段 | **3 个编译失败、1 个运行时语法报错、3 个功能测试 FAIL、3 个无自检断言、仅 1 个上游 RV32I 基线 PASS** | **无任何 SEHTAG 论文实验通过** | ① `Jtag_test.v` 无 `module` 声明、`mcu_security_testbench.v` 端口不匹配 4 错、`tb_wrtag.v` 层次引用不存在 3 错、`tb_tinyriscv_wrplm.v` `$sformat` 非法；② `bnbcache_tb` 2/13 FAIL、`fnst_tb` 全 FAIL、`tcu_tb` 11/40 FAIL；③ 唯一打印 `TEST_PASS` 的 `tinyriscv_soc_tb.v` 仅运行上游 tinyriscv 的基础 RV32I 通用测试 | **测试台大面积失修（极低）** |

---

## 二、分任务详细技术证据（M1–M6）

### 任务 M1：Table IV（指令级延迟）与 `sehtag_experiment_starter` 可编译性及 CSR 审计

#### 1. 源码与编译实测
审计文件：`sehtag_experiment_starter/microbench/instruction_latency.c`、`common/sehtag_instr.h`、`common/perf_counter.h`、`common/platform_stub.c`、`Makefile`。

- **模式 A（`SEHTAG_NATIVE=1`，尝试编译论文宣称的原生 SEHTAG 指令）**：
  - `common/sehtag_instr.h:20,34,42,47,53-56,62-64` 直接在内联汇编中写入标准 RISC-V 工具链不存在的助记符：`halloc`、`hfree`、`LDMeta`、`setsl`、`setrust`。
  - 实测 `riscv-none-embed-gcc -march=rv32im -mabi=ilp32 -O2 -DSEHTAG_NATIVE=1` 汇编阶段立即失败：
    ```text
    Error: unrecognized opcode `halloc s0,s0,15'
    Error: unrecognized opcode `hfree s0'
    ```
  - 仓库内不存在任何自定义 binutils/GAS 补丁或 `.word` 机器码宏替代实现。
- **模式 B（默认 `Makefile` 参数，`-nostdlib`、无 `-lgcc`）**：
  - 实测编译链接全部 7 个 starter 程序均失败，统一报错：
    ```text
    undefined reference to `__umoddi3'
    undefined reference to `__udivdi3'
    ```
    原因：`common/test_log.h` 的 `log_u64()` 对 64 位 `uint64_t` 做 `/ 10` 与 `% 10` 运算，在 RV32IM `-nostdlib` 下缺少 `libgcc` 64 位除法辅助函数。
- **模式 C（手动补 `-lgcc` 后的默认模式）**：
  - 链接进入 `common/platform_stub.c:29-33`，其中：
    - `platform_sehtag_halloc()` 直接 `return 0;`（空指针）；
    - `platform_sehtag_hfree()`、`platform_sehtag_ldmeta()`、`platform_sehtag_setsl()`、`platform_sehtag_setrust()` 全部为空函数体。
  - `instruction_latency.c:39` 将 `halloc` 返回值 `0` 直接解引用写入，在真实硬件上会写地址 `0x0` 触发非法访存或损坏 ROM/Flash 映射，且测得的仅是空函数调用耗时，与任何 SEHTAG 硬件延迟无关。

#### 2. 性能计数器与 CSR 核查（`rtl/core/csr_reg.v`、`rtl/core/defines.v`）
- `common/perf_counter.h:6-7` 默认将 `#define SEHTAG_COUNTERS_AVAILABLE 0` 关闭，并引用 `mcycle (0xB00)`、`minstret (0xB02)` 以及 13 个 SEHTAG 性能计数器 `0x7C0–0x7CC`。
- 核查 `rtl/core/defines.v:125-132, 191-196` 与 `rtl/core/csr_reg.v:167-206`：
  - 实际仅实现：`CSR_CYCLE (0xC00)`、`CSR_CYCLEH (0xC80)`、`MTVEC (0x305)`、`MCAUSE (0x342)`、`MEPC (0x341)`、`MIE (0x304)`、`MSTATUS (0x300)`、`MSCRATCH (0x340)`，以及 3 个自定义 CSR：`PLBR (0x800)`、`BNBSP (0x801)`、`SAFETY_CTRL (0x803)`。
  - **`mcycle (0xB00)`、`minstret (0xB02)` 与 `0x7C0–0x7CC` 全部未实现**（读取走 `default: data_o = 32'h0`）。
- **CY63300 实硅兼容性**：`sehtag_experiment_starter` 的链接脚本 `platform/generic/link.ld` 面向 `0x80000000`（256 KB RAM），与 CY63300（Flash `0x00000000` 64 KB / SRAM `0x20000000` 64 KB）地址空间完全不符，且 CY63300 既无 HAT/MetaCache 硬件也无 `mcycle`/`0x7C0–0x7CC` CSR，无法运行。

---

### 任务 M2：Table V / VI / XI / XIII（FPGA 资源与容量扫描）及 RTL 微架构核查

#### 1. 综合与分析脚本实测
- **`sehtag_experiment_starter/fpga/vivado_sweep.tcl:7-8`**：
  - 试图打开工程 `open_project sehtag.xpr` 并通过 `set_property generic "TAG_WIDTH=... HAT_ENTRIES=... METACACHE_ENTRIES=..."` 扫描配置。
  - 全仓库扫描结果：**`0` 个 `.xpr` Vivado 工程、`0` 个 `.rpt` 综合/时序报告、`0` 个实验结果数据 `.csv`**（仅有配置表 `experiment_matrix.csv`）。
  - 在 `rtl/` 中检索 `TAG_WIDTH`、`HAT_ENTRIES`、`METACACHE_ENTRIES`：顶层 `tinyriscv_soc_top.v` 与 `tinyriscv.v` **均未声明这 3 个 Verilog `parameter`**；`HAT_ENTRIES (256)` 和 `TAG_WIDTH (4)` 仅为 `defines.v:213,217` 写死宏，`METACACHE_ENTRIES` 在 `rtl/` 中**完全不存在**。即使存在 Vivado 工程，`generic` 传参也完全不起作用。
- **`sehtag_experiment_starter/scripts/check_consistency.py` 实测**：
  - 无参数运行直接崩溃：`IndexError: list index out of range`（直接索引 `sys.argv[1]`）；
  - 传入仓库唯一 CSV `experiment_matrix.csv` 后，全部 20 行输出 `test failed: None`。
- **`rtl/core/tinyriscv.v:1240-1276`（关键发现：HAT 在顶层被硬连线禁用）**：
  - 虽然 `tinyriscv.v:1240` 例化了 `u_hat`（`mcu_memory_security`），但 `tinyriscv.v:1272-1276` 将全部驱动输入写死为常量 `0`：
    ```verilog
    assign hat_enable    = 1'b0;
    assign hat_operation = 3'b000;
    assign hat_addr      = 32'h0;
    assign hat_size      = 16'h0;
    assign hat_tag       = 4'h0;
    ```
  - 同时 `memory_security_instruction_handler.v` 和 `mcu_security_system.v` 在 `tinyriscv.v` 与 `tinyriscv_soc_top.v` 中**从未被例化**。任何真实的 Vivado 综合都会经由常数传播将 `u_hat` 主体逻辑裁剪殆尽，绝不可能得到论文 Table V/VI/XI 中完整的 HAT LUT/FF/BRAM 面积数据。

#### 2. 论文宣称 6 项微架构特性逐项 RTL 对照

| # | 论文宣称微架构特性 | RTL 实际状态 | 精确文件与行号证据 |
| :-: | :--- | :--- | :--- |
| 1 | 16-bit 代际计数器（`gen`/`gen_snapshot`/`GEN_MISMATCH`） | **部分存在但未贯通（死代码）** | `defines.v:258` 定义 `GEN_WIDTH 16`；`mcu_memory_security.v:40,341` 有 `ptr_alloc_count[255:0]`；`bnbcache.v:87,109,340-343` 有 `bnb_lookup_gen[7:0]`。但 `ERR_GEN_MISMATCH` (`defines.v:247`) 全仓**零引用**；`gen_snapshot` **不存在**；`bnb_lookup_gen` 与 `ptr_alloc_count` 无同步通路；且因 `hat_enable=0` 导致 `hat_ptr_gen` 恒为 `0`，`bnbcache.v:340` 比较逻辑永久旁路 |
| 2 | 32-bit 版本化 PID 与 `MetaIndex` | **完全不存在** | `bnbcache.v:65` 仅存 3-bit 槽号 `reg[2:0] bnb_index[31:0]`；`ptr_id` 仅为普通无版本递增计数器（`csr_reg.v:53,89,157`），无 `MetaIndex` 结构 |
| 3 | 标签感知 LRU 替换（`(SL, T)` 加权） | **完全不存在** | `bnbcache.v:79,115-116,191-218` 仅实现简单 3-bit 轮询计数器 `round_robin_counter`（`% 8`），无任何 LRU 状态位或 `(SL, T)` 权重计算 |
| 4 | HAT 容量可参数化 `64/128/256/512` | **完全不存在（且池上限仅 32 对象）** | `defines.v:213` 写死 `` `define HAT_ENTRIES 256 ``、`mcu_memory_security.v:55-56` 写死 `reg [7:0] search_index`；更致命的是 `mcu_memory_security.v:75,498-509` 中 `memory_pool_bitmap` 仅 **32 bit**，物理锁死最多 32 个存活对象（`32 × 256 B = 8 KB`，最大有效占用仅 12.5%） |
| 5 | MetaCache 容量可参数化 `4/8/16` | **完全不存在** | `bnbcache.v:137-187` 全部写死为 8 项展开 `if/else if` 链与 `[7:0]`、`reg[2:0]`、`% 8` |
| 6 | 8-entry FIFO 隔离队列 + 4-entry 最近释放表 | **存在但语义与论文矛盾** | `mcu_memory_security.v:45-48,400-408` 有 `quarantine_queue[7:0]`、`L51-52,118-122,411-412` 有 `last_freed_addrs[3:0]`；但 `SEARCH`（`L289-301`）遇 `MEM_QUARANTINE` **直接立即重分配**而不等待隔离队列满 8，且 `FREE`（`L388`）立即清零 `memory_pool_bitmap`；同时重分配不清理 `last_freed_addrs`，导致再次释放合法新对象时**误报 `ERR_DOUBLE_FREE`**（见任务 M5 仿真证据） |

---

### 任务 M3：Table VII（`sensor_control.c` 传感器控制与故障注入）

审计文件：`sehtag_experiment_starter/app/sensor_control.c`（148 行）、`platform/generic/link.ld`。

1. **内存爆仓（无法在任何 256 KB 以下 MCU 链接，更远超 CY63300 64 KB SRAM）**：
   - `sensor_control.c` 声明静态数组 `irq_log[100000]`（3.2 MB）与 `packet_log[100000]`（1.6 MB），仅 `.bss` 即达 **4.8 MB**（CY63300 64 KB SRAM 的 **75 倍**）。
   - RV32IM 默认与 `+lgcc` 链接均报错溢出 `link.ld`（256 KB RAM）达 **`4,544,624` 字节**；`SEHTAG_NATIVE=1` 在汇编阶段直接因 `halloc/hfree/LDMeta/setsl/setrust` 报错终止。
2. **PC 宿主机编译实测**：
   - 使用 MinGW `gcc` 编译链接 `sensor_control.c + platform_stub.c` 失败：`platform_stub.c` 使用 ELF 风格的 `__attribute__((weak))` 声明 `platform_putc/platform_init` 等函数，在 Windows PE/COFF 链接器下报 `undefined reference`。
3. **攻击场景与控制流逻辑缺陷**：
   - Case 5（`sensor_control.c:88-89`）：仅做越界读，并非非法指针算术/篡改；
   - Case 6（`sensor_control.c:90-95`）：全程未调用 `sehtag_setrust` 或 `sehtag_setsl`，无法测权限域违例；
   - `SEHTAG_HOST_EMULATION=1` 分支（`L109`）直接无条件 `return 1u;` 假定拦截成功；
   - `SENSOR_POLLING_TEST=0` 且 `platform_timer_*` 为空壳时，`main()` 进入永不退出的死循环。
4. **RTL 故障注入测试台核查**：`rtl/tb/` 下**不存在**任何对应 Table VII 传感器或故障注入的仿真测试台。

---

### 任务 M4：Fig. 6–7 & Table IX（SPEC CINT2006 + MiBench 5 项对比）

#### 1. SPEC CINT2006 目录完整性与 `spec.elf` 构建实测
- 目录 `test/spec_benchmarks/` 仅含 **7 项**（`astar.c`、`bzip2.c`、`hmmer.c`、`lbm.c`、`libquantum.c`、`mcf.c`、`sjeng.c`），论文 Fig. 6/7 中的 **`445.gobmk` 与 `433.milc` 完全缺失**。
- 使用仓库标准 `test/link.lds` 与 `-march=rv32im -mabi=ilp32 -O2` 成功构建完整 `spec.elf`：
  - `size spec.elf`：`text = 42,612 B`、`data = 2,112 B`、`bss = 77,632 B`、`dec = 122,356 B`。
  - **CY63300 不可运行原因（双红线违例）**：
    1. **SRAM 爆仓**：仅静态 `data + bss = 79,744 B` 已超过 CY63300 64 KB（65,536 B）SRAM，尚未计入 `test/link.lds` 要求的 16 KB 栈（`_sp = 0x20020000`，假设 128 KB RAM / 256 KB Flash）；
    2. **子字写指令不兼容**：反汇编统计含大量 `sb`/`sh` 指令，包括 `bzip2.o`（`sb=6, sh=1`）、`astar.o`（`sb=5`）、`xprintf.o`（`sb=11`）、`riscv_irq.o`（`sb=3`），在 CY63300 写死 32-bit WORD 的 AHB 桥上会破坏相邻字节。

#### 2. Table IX 五项 `.text` 体积与论文 BASE `.text` 精确对照
分别以 `riscv-none-embed-gcc -march=rv32im -mabi=ilp32 -O2` 构建单 benchmark 最小可执行 ELF（含启动与库）并统计 `.o` 与最小 ELF `.text` 字节数及子字写指令：

| Table IX 基准项 | 源码单目标 `.o` `.text` (B) | 独立最小 ELF `.text` (B) | 独立最小 ELF `data+bss` (B) | 论文宣称 BASE `.text` (B) | 论文 / 实测最小 ELF 倍数 | 子字写指令 (`sb`/`sh`) |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **MiBench-CRC32** (`crc.c`) | 1,397 | 3,684 | 16,468 | **6,144** | **1.67×** | `xprintf.o`: `sb=11` |
| **MiBench-AES enc** (`aes.c`) | 3,141 | 4,068 | 18,516 | **11,264** | **2.77×** | `aes.o`: **`sb=33`** |
| **MiBench-dijkstra** (`dijkstra.c`) | 837 | 3,136 | 37,468 | **12,806** | **4.08×** | `xprintf.o`: `sb=11` |
| **SPEC-429.mcf** (`mcf.c`) | 903 | 3,212 | 38,044 | **28,810** | **8.97×** | `xprintf.o`: `sb=11` |
| **SPEC-462.libquantum** (`libquantum.c`) | 2,908 | 12,380（含软浮点库） | 18,640 | **24,074** | **1.94×** | `xprintf.o`: `sb=11` |

> **关键结论**：所有 5 项仓库微缩源码编译出的代码体积仅为论文 Table IX BASE `.text` 的 `11%–60%`（`429.mcf` 相差近 **9 倍**），说明论文 Table IX 数据绝对不是由本仓库 `test/spec_benchmarks/` 与 `test/mibench/` 代码编译测得。

#### 3. PC 宿主机实跑结果与 `Instret` 数量级比对（发现多处功能性 Bug 与 OOM）
在 MinGW `gcc -O2` 下独立编译运行全部 7 项 SPEC + 3 项 MiBench：
- **耗时与工作量极度缩水**：除 `libquantum` 耗时 13 ms 外，其余 9 项宿主机 `clock()` 耗时均为 `0 ms`。
  - `crc.c`：仅计算 57 B × 1,000 = 57 KB 数据（估算 `~0.4M` 指令 vs 论文 `50.384M`，**差 >125×**）；
  - `aes.c`：仅加密 64 块 = 1 KB（估算 `~0.13M` 指令 vs 论文 `43.216M`，**差 >300×**）；
  - `dijkstra.c`：64 节点算 20 条最短路（估算 `~0.5–1.5M` 指令 vs 论文 `18.537M`，**差 12×–35×**）；
  - `mcf.c`：运行输出 `total_cost=0`（未更新流，`mcf_primal_beacon` 第 0 轮即退出，估算 `~0.5–1M` 指令 vs 论文 `100.472M`，**差 >100×**）。
- **严重逻辑错误与必然 OOM**：
  - `sjeng.c`（`L252-295`）：运行输出 **`total_moves=0`**。原因：`sj_init_board()` 初始化标准国际象棋开局后，`sj_find_best_move(3)` 仅调用 `sj_generate_captures()` 生成吃子走法；开局不存在任何吃子步，因此 `n_moves=0`、`best_move=-1`，外层循环第 0 步即 `break`！
  - `hmmer.c`：运行输出有符号整数溢出负值 `Forward=-1809069719`。
  - `libquantum.c`：`quantum_hadamard` 连续 20 次将态矢量数组翻倍而不合并基态，最终态数 `size = 1,048,576`，动态 `malloc` 需求超过 **12.58 MB**，在 CY63300 64 KB SRAM 上必然 OOM 崩溃。

---

### 任务 M5：Table X / XII / XIV（5 项压力测试与 RTL 状态机直接仿真验证）

#### 1. 5 项压力测试编译实测（`sehtag_experiment_starter/stress/*.c`）
- `SEHTAG_NATIVE=1`：全部 5 项在汇编阶段因虚构助记符 `halloc/hfree/LDMeta/setsl/setrust` 报错失败。
- 默认 `Makefile`（无 `-lgcc`）：全部 5 项因 `__umoddi3/__udivdi3` 链接失败。
- 手动补 `-lgcc`（链接空壳 `platform_stub.c`）：
  - 4 项链接成功（但运行时全调用空壳 stub）：`quarantine_saturation`（`text=5004, bss=124`）、`hat_exhaustion`（`text=5196, bss=1072`）、`metacache_workset`（`text=5492, bss=300`）、`adversarial_alloc`（`text=5036, data=4, bss=1324`）；
  - `wcet_isr` **仍链接失败**：`.bss` 占 **2.4 MB**，溢出 `link.ld` 256 KB RAM 达 **`2,142,708` 字节**（CY63300 SRAM 的 37.5 倍）。

#### 2. 对 `rtl/core/mcu_memory_security.v` 的独立 `iverilog` 实证仿真（直接证伪 Table X & Table XII）
我们在隔离目录 `m6_tb/tb_audit_hat_fsm.v` 中直接对原始未修改的 `rtl/core/mcu_memory_security.v` 施加标准激励（等待复位后 256 周期 `INIT` 完成，再依次测试隔离队列、双重释放与 33 次连续分配），实际 `vvp` 输出如下：

```text
=== A. Quarantine bypass test (alloc #1 -> free #1 -> immediate alloc #2) ===
  alloc #1: ok=1 err=0 ec=0x0 addr=0x20000000 cycles=3 state_hat0=01
  free  #1: ok=1 err=0 ec=0x0 cycles=2 state_hat0=11 q_count=1
  immediate realloc: ok=1 err=0 ec=0x0 addr=0x20000000 (reused_same_addr=1) cycles=3 state_hat0=01 q_count=0
=== B. Double Free test on newly allocated address ===
  free #1: ok=0 err=1 ec=0x8 cycles=1
  free #2 (double free): ok=0 err=1 ec=0x8 cycles=1
=== C. Sequential 33 allocations (testing 32-bit pool bitmap cap & linear search latency) ===
  alloc #1:  ok=1 err=0 ec=0x0 addr=0x20000000 cycles=3
  alloc #2:  ok=1 err=0 ec=0x0 addr=0x20000100 cycles=4
  alloc #16: ok=1 err=0 ec=0x0 addr=0x20000f00 cycles=18
  alloc #32: ok=1 err=0 ec=0x0 addr=0x20001f00 cycles=34
  alloc #33: ok=0 err=1 ec=0x3 addr=0x20001f00 cycles=35
```

上述实测数据形成三条不可辩驳的物理证伪：
1. **证伪 Table XII（HAT 50%–99% 占用 / 10.3–20.6 周期）**：第 33 次分配即返回 `ec=0x3 (ERR_POOL_EXHAUSTED)`，最大仅支持 **32/256 = 12.5%** 占用；且因线性扫描 `search_index`，第 32 次分配单次延迟已高达 **34 周期**（`cycles = 2 + slot_index + 1`）。RTL 物理上根本无法达到 50%–99% 占用，也不存在 10.3–20.6 周期的分配延迟。
2. **证伪 Table X 与 `hat_exhaustion.c:55`（隔离队列阻断立即复用）**：Test A 证实 `OP_HFREE` 将槽位标为 `2'b11 (MEM_QUARANTINE)` 且 `q_count=1` 后，紧接着的 `OP_HALLOC` 在 3 周期内**直接将同一地址 `0x20000000` 立即重分配**（`reused_same_addr=1, q_count=0`），隔离队列形同虚设。
3. **发现 RTL 误报缺陷（Test B）**：刚合法重新分配出的活跃对象 `0x20000000`（`hat_table[0][9:8]=2'b01`）在第一次合法 `OP_HFREE` 时即被 1 周期拦截为 **`ec=0x8 (ERR_DOUBLE_FREE)`**，因为重分配路径未清除 `last_freed_addrs[3:0]` 中残留的旧地址记录。
4. **证伪 Table XIV（MetaCache 工作集 WS4–WS32）**：`bnbcache.v` 仅 8 槽轮询（无 LRU/标签权重），`csr_reg.v` 无 `0x7C0–0x7CC` 命中/缺失计数器，且 `tinyriscv.v` 禁用 `u_hat`。

---

### 任务 M6：Section VI-I（Juliet）、`vuln_tests/`、协议测试及全部 `rtl/tb/*.v` 仿真扫盲

#### 1. Section VI-I（Juliet Test Suite）全仓检索
- 在 `Repo_Fanglongrui` 全仓检索 `juliet` 及论文常见 CWE 编号（`CWE-121/122/124/126/127/415/416/476/690/761`）：**全部 `0` 命中**。仓库完全不包含 Juliet 漏洞测试集或相关统计脚本。

#### 2. `test/vuln_tests/` 与 `test/main.c + scheme.c` 审计与实跑
- **`test/vuln_tests/vuln_tests.c`（558 行）**：
  - 并非 Juliet，而是 7 个纯软件手工演示函数（栈阴影返回地址覆盖、静态数组越界改 key、3 槽静态数组 `g_heap[3]` 演示堆溢出/UAF/Double Free、16-bit 整数截断、所谓未初始化内存实际 `L337-340` 显式拷贝 `old_cred` 到 `new_cred` 且空指针写默认宏关闭、函数指针覆写、伪造 `boot_image` 结构体篡改且 `mtvec` 写默认关闭）。**全程零 SEHTAG 指令、零硬件保护验证**。
  - **RV32IM 构建**：按其 `Makefile` 默认 `-O0` 编译链接成功：`text=9,036 B, data=8 B, bss=8,396 B, dec=17,440 B`，含 **`sb=37, sh=3`**（`-O2` 下 `text=6,344 B, sb=82, sh=0`）。`vuln_tests/link.lds` 定义 `flash 256K, ram 128K, stack 8K @ 0x2001E000..0x20020000`——**栈顶位于 CY63300 64 KB SRAM 之外，且核心字节拷贝函数 `bytes_set`/`bytes_copy`/`write_u32_le` 全部依赖 `sb`，无法在 CY63300 正常运行**。
  - **PC 宿主机运行**：补充最小 `xprintf`/`uart_init` 桩后可完整执行 7 项演示，输出 `hijack_counter = 0x00000004`、`uaf_alias_same_chunk = 1`、`double_free_alias = 1`，随后进入 `while(1)`。
- **`test/main.c + test/scheme.c`（协议演示）**：
  - 实质为一个与 SEHTAG 内存安全完全无关的「基于 SM3 与时间布隆过滤器（TBF）的 5 设备 IoT 批量验签协议演示」。
  - **RV32IM 构建（`-O2`）**：`text=10,760 B, data=0 B, bss=31,536 B, dec=42,296 B`，含 **`sb=51, sh=2`**；使用 `test/link.lds` 栈地址 `0x2001C000..0x20020000`（超出 CY63300 64 KB SRAM），且调用 `HDURiscv_trng` 外设。
  - **PC 宿主机运行**：补充 `xprintf`/TRNG 桩后成功跑通并输出 `Result: Batch verification successful!`。

#### 3. 全部 11 个 `rtl/tb/*.v` 测试台 `iverilog` + `vvp` 实测汇总（每项 20 秒超时保护）

| # | 测试台文件 (`rtl/tb/`) | 编译状态 | 仿真状态 | 实测关键输出与失败根因 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `Jtag_test.v` | **FAIL** | 未运行 | 无 `module`/`endmodule` 声明，仅为散落的 `task` 代码片段（`No top level modules`） |
| 2 | `mcu_security_testbench.v` | **FAIL** | 未运行 | 实例化 `mcu_security_system` 时连接了不存在的 4 个端口 `mem_addr_o/mem_data_o/mem_we_o/mem_data_i`（4 项 elaboration 错误） |
| 3 | `tb_wrtag.v` | **FAIL** | 未运行 | `L61-63` 层次引用 `u_tinyriscv.u_regs.tags[5..7]` 不存在（3 项 elaboration 错误） |
| 4 | `tb_tinyriscv_wrplm.v` | PASS | **FAIL (rc=1)** | `L71-94` 10 处 `$sformat(decode_instruction, ...)` 非法将函数名作为首个参数，运行即报错退出 |
| 5 | `bnbcache_tb.v` | PASS | **FAIL (11/13)** | Test 4 读回 `base=00000000` 错误、Test 6 下界越界检查（below base）失败 |
| 6 | `fnst_tb.v` | PASS | **FAIL (几乎全败)** | 编译期报 `memory[1024..1027]` 数组越界返回 `'bx`；Test 1/2/3 的内存写读回全为 `0xxxxxxxxx`，`BnBSP` 更新全败 |
| 7 | `tcu_tb.v` | PASS | **FAIL (29/40)** | 共 40 个用例 **11 项 FAIL**（`Test failed: Found 11 errors`），如双指针相加 `tag=1 + tag=1`（Case 5）与 `mul/div`（Case 7/36）均未触发 `illegal=1`，分支指令（Case 11/31）输出 `illegal=x` |
| 8 | `tb_rdspreg.v` | PASS | 结束（无断言） | 打印 `PLBR=0x700, BnBSP=0x18`，但执行 `ADDI x5, x0, 0xAABB0000` / `WRSPREG` 期间寄存值未发生任何预期变化（与日志文案不符） |
| 9 | `tb_wrspreg.v` | PASS | 结束（无断言） | `PLBR` 停留 `0x2a`、`BnBSP` 停留 `0x18`，后续 `ADDI 0x1234`、`0x54321` 及 `WRSPREG` 更新全部未生效 |
| 10 | `rom_execution_test.v` | PASS | 结束（无断言） | 11 条手工指令跑完后 `PC` 冲出 ROM 区间到达 `0x41c`（读出 `ROM_DATA=0xxxxxxxxx`），测试台甚至通过 `force hold_flag=0` 强拉内部信号 |
| 11 | `tinyriscv_soc_tb.v` | PASS | **PASS** | 打印 `TEST_PASS`（57.89 µs），但核查 `L498-692` 机器码实为**上游开源 tinyriscv 自带的标准 RV32I 基础测试程序**，未涉及任何 SEHTAG 扩展或安全实验 |

---

## 三、零基础大白话核心总结（可直接转发导师，191 字）

> 纯软件实测证实，仓库除 Table VIII 外实验均无法复现：1）延迟、传感器与压力测试均为编不过的空壳，依赖虚构汇编与未实现计数器，静态内存达 2.4–4.8 MB（远超 CY63300 64 KB）；2）RTL 顶层写死禁用 HAT，实仿上限仅 32 对象且隔离失效，与论文矛盾；3）SPEC 缺 2 项且为有错微缩版，Juliet 全缺，11 个仿真仅 1 个原始基线通过。
