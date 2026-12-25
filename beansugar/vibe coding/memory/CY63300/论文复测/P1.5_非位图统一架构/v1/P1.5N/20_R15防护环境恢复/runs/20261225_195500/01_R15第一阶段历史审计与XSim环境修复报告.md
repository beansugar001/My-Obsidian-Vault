# R15 第一阶段｜历史日志审计与 XSim 环境修复报告

- **执行时间**：2026-12-25 19:51–19:56（本地时间）
- **运行批次**：`20261225_195500`
- **任务范围**：严格遵循 `04_Gemini_R15历史审计与XSim环境修复.md`，本轮仅完成 **A（只读审计历史记录）** 与 **B（只修 XSim 运行环境，并通过两次独立纯时钟仿真验证）**。
- **合规声明**：未启动任何 HAT、整核、MiBench、综合、布局布线、上板或后台定时任务；未修改任何 RTL、固件、测试台原件及桌面 Word；所有新运行与临时文件均置于 D 盘（运行前后 C 盘余量 `6.02 GB → 5.95 GB`，D 盘余量 `21.03 GB`）。

---

## 一、任务 A：历史 SEHTAG 防护开启流程、源码及实验日志审计

### 1.1 历史证据总表（四层独立裁决：开关 / 实际受检 / 覆盖 / 全量完成）

> 严格区分**已观测事实**与**推断/待核**；缺失证据记为 `未知/待核`；结构化明细同步保存于同目录 `02_历史证据总表.csv`。

| 编号 | 历史实验 / 样本 | 平台与版本 | 关键证据路径与行号/波形时间 | 对象登记与标签写入 | CSR 0x803 写与读回 / 保持区间 | 合法访问与拒绝副作用 | 开关成立 | 实际受检 | 预期对象覆盖 | 全量完成 | 性质归类 |
| --- | --- | --- | --- | --- | --- | --- | :---: | :---: | :---: | :---: | --- |
| E1 | 2026-11-16 启动与分配（自然启动） | 公开 RTL（`Repo_Fanglongrui` `189fff5`，Icarus Verilog 12.0，GCC 8.3.0） | `2026-11-16_SEHTAG_启动与分配/SEHTAG_启动与分配报告.md:L7-12`、`boot_tb.run.log:L2-3`（`$finish @ 196000 ps`） | 无访存与对象登记；独立 `mcu_memory_security` 由 TB 直驱分配 32 B（`0x20000000`），与 CPU 顶层断连（`tinyriscv.v:1272-1276` `hat_enable=0`） | 读回 `0→1`，`enable=1`，`mcause=0`，完成标记 `0x60` | 无访存请求 | 是（开关链路） | 否（无访存） | 否 | 否 | 单次开关+孤立模块诊断 |
| E2 | 2026-11-16 CPU 合法路径 | **本地仿真适配版**（`build_sim_adapter.py` 修改自 `189fff5`，Icarus Verilog 12.0） | `2026-11-16_SEHTAG_CPU合法路径/SEHTAG_CPU合法路径验证报告.md:L7-13`、`run.log:L2-3`（`$finish @ 3106000 ps`） | 适配器增加试验用分配编码、等待、HAT 请求与 BnBCache 登记；分配 32 B 对象（`0x20000000`）并写回指针 | 开启保护，两笔访存期间观测到安全使能与 BnBCache 查询有效 | 1 笔对象内字写 + 1 笔字读（`0x1234ABCD`）正确，`mcause=0`；无负向/越界用例 | 是（适配版） | 是（单对象 1W1R） | 否（仅单堆对象，无栈/静态/负向） | 否 | 本地适配版单对象正对照 |
| E3 | 2026-11-18 检查位使能仿真 | 参考 RTL（Icarus Verilog 12.0） | `2026-11-18_SEHTAG_检查位使能仿真/reference.log:L2-8`、`zero_control.log:L2-8`（`$finish @ 456000 ps`） | 无对象登记与访存 | 正常组：`0x28→0`, `0x3c→1`, `0x48→1`, `0x54→0`, `0x60→0`，`enable_edges=1/1`；对照组固定 0：`enable_edges=0/0` | 无访存 | 是（开关链路） | 否 | 否 | 否 | 开关链路对照诊断 |
| E4a | 2026-11-21 栈对象登记（样片只读快照） | **CY63300 实物样片**（436 B 旧镜像 `sha256=4451545F...5EA584CC`） | `2026-11-21_CY63300_栈对象登记/第1项续_栈对象登记与开检查后阶段_20261121.md:L15,L25-34,L54,L64-67` | 反汇编无 WRPLM/LDBNB/WRTAG；JTAG 直读 PLM `0x70000000..0F` 全 0（**未登记**） | F 段写完 `0x4D533141` 后开检查执行 `0x118: sw t1,8(sp)`，之后无任何阶段标记；**hang vs 递归陷阱分不开（待核）** | 无开启后的合法对照 | 未知/待核 | 未知/待核 | 否 | 否 | 实物只读诊断 |
| E4b | 2026-11-21 栈对象登记（参考 RTL 四轮） | 公开 RTL（`189fff5`，Icarus Verilog 12.0，`plm.v` 仅 4 字/2 ID） | 同上报告 `L55-60,L75-80` | `WRPLM (0x7B)` + `LDBNB (0x6B)` + `WRTAG (0x5B, rs1==rd)` 登记链可用，但仅支持 2 个 ptr_id | `csrw 0x803, 1` 开启 | `bnbcache.v:326-356` 存在 **1 拍寄存错位**：越界写可先提交（v3 T1/v4 T2），合法写可误报 `mcause=5`（v3 T3） | 是 | 有缺陷（错拍） | 否 | 否 | 参考 RTL 缺陷诊断 |
| E5a | 2026-12-01 第 1 项硬件全防护（门禁 1 离线） | 公开 RTL（`189fff5` 双模式：`normal_plm_mtvec` 与 `silicon_replica_zero_lw_vec004`） | `2026-12-01_CY63300_第1项_SEHTAG硬件全防护_离线门禁/CY63300_第1项_SEHTAG硬件全防护_门禁1离线验证报告_20261201.md:L34,L45-73` | 512 B 单页固件执行 `WRPLM base/bound`（`0x088/0x08C`）、`LDBNB base/bound`（`0x094/0x098`）、`WRTAG=1`（`0x0A0`）登记栈帧 `[0x2001FEE0, 0x2001FEEF]` | 分段 `csrsi 0x803, 1` 开启、异常入口 `csrw 0x803, zero` 关闭；邮箱 `csr_803_final=0` | H1 双连合法写 PASS；**H2 首笔越界写 `0x2001FEF0 (guard_slot)` 已提交 `0xBAD01111`**（1 拍寄存 `bnbcache` 吸收），次笔写 `saved_ra (0x2001FEF4)` 零提交拦截（`mcause=5`）；H3 无标签写当拍零提交拦截 | 是（分段） | 是（H1–H3） | 否（仅 16 B 合成栈槽，非 MiBench） | 否 | 门禁 1 离线安全用例 |
| E5b | 2026-12-01 第 1 项硬件全防护（门禁 2 实物） | **CY63300 实物样片**（DAPLink 100 kHz JTAG，`runtime_entry=0x00080000`） | `2026-12-01_CY63300_第1项_SEHTAG硬件全防护_实物结果/CY63300_第1项_SEHTAG硬件全防护_实物测试报告_20261201.md:L8,L13-18,L58-92,L102-117` | 同上 512 B 锁定镜像（`sha256=df9c7ac1...`）；但实硅 `0x70000000` PLM 读返回全 0，导致 `bnbcache` 上下界疑似为 `0/0` | 分段 `csrsi 0x803, 1` 开启，异常跳转 `vec004` 后清 0；`csr_803_final=0` | **实硅总评 `FAIL_ITEM1_SEHTAG_HW`**：**H1 双连合法写误报**（`h1_trap_cnt=1`，首写 `0x2001FEE0` 提交 `0x41414141`，次写 `0x2001FEEC` 被零提交拦截保持 `0x1111000C`）；**H2 首越界写 `0x2001FEF0` 提交 `0xBAD01111`**，次写 `saved_ra` 零提交保护（`0x000801BC`）；H3 当拍零提交保护（`mcause=5`） | 是（分段） | 是（但 H1 误报 + H2 首写提交） | 否（非 MiBench） | 否 | 实物安全用例失败记录 |
| E6 | IX13 五组 `strict`（CRC32 / AES 编码 / Dijkstra / MCF / Libquantum） | 本地 `IX13/diag.vvp`（Icarus Verilog 12.0，旧 EX 标签检查路径） | `IX13/paired/O2/<case>/strict/{diag.log, diag.trace, disasm.log}`（明细见 1.2 节） | 仅对静态数组发 `WRPLM` 与错误编码的 `WRTAG (rs1=0)`（全部 `TAG_MISS`）；**全程从未给 `sp (x2)` 登记或打标签** | 启动后执行 `csrrwi zero, 0x803, 1`（`0x8030d073`），无读回 | 开启后第一条栈写 `sw ..., off(sp)` 立刻被拒（`rs1=2, tag=0, req=0, we=0`），`diag.v:172` 直接 `$finish` 退出，应用主循环 0 执行 | 是（写入后即停） | 仅拦截首笔栈写 | 否（`sp` 未登记，应用未运行） | 否（中止） | 历史失败诊断样本 |
| E7 | 历史 MiBench BASE（含 R6B/R6C/R6D/R8A/R8B/R8C/R10A/R10B/R10C/R11S/R12H/R13F/R14C） | `BASE_MODE=1` 整核（Vivado XSim 2022.2 / 2025.x） | 见各轮正式回传包及 `各表优化策略.md:L27` | 未开启 SEHTAG 防护（`BASE_MODE=1` 绑定 `hat_enable=0, reject=0`） | 未开启 `CSR 0x803` | N/A（关闭保护） | 否 | 否 | 否 | 是（仅 BASE 口径） | BASE 对照（不可作 SEHTAG 成绩） |
| E8 | R15_0_1 原型（`security_smoke` / `tb_hat_unit` / `tb_clock_probe`） | R14C 独立副本 RTL（Vivado 2022.2，位于含中文路径 `C:\Users\24796\Documents\组\R15\R15_0_1`） | `R15_0_1/{clock.xsim.txt, hat.xsim.txt, xsim.stdout.txt, probe.stdout.txt, xsim.log}` | `start.S` 仅用 `halloc` 分配 64 B 给 `sp`，无 `CSR 0x803` 写入/读回 | `CSR 0x803` 保持复位值 `0` | **XSim 未产生任何仿真推进与结束标志**（连 `Time resolution is 1 ps` 都未输出） | 否 | 否（未跑通） | 否 | 否 | 未验证原型（环境受阻） |

---

### 1.2 IX13 五组 `strict` 从启动到首笔被拒栈写逐项追踪

来源：`C:\Users\24796\Documents\组\IX13\paired\O2\<case>\strict\`（`diag.log`、`diag.trace`、`disasm.log`）。

**共同事实（100% 实证）**：
1. 全部 5 个程序在 `0x000`–`0x004` 通过 `auipc sp, 0x20010` + `addi sp, sp, -16` 将 `sp (x2)` 初始化为 `0x2000fff0`。
2. 从 `0x000` 到首笔被拒栈写的全部指令轨迹中，**没有任何指令对 `sp (x2)` 执行 `WRTAG`/`LDBNB`/`WRPLM`/`halloc`**，`sp` 身份自始至终**从未建立**（`tag=0`）。
3. 启动阶段虽对部分静态缓冲区发出了 `WRTAG`（`0x0010035b`，`rd=t1(x6)`，**`rs1=x0`**）与 `WRPLM`，但因 `rs1=0` 不符合 `tinyriscv.v` 以 `rs1` 查 `ptr_valid` 的要求，日志全部记录 `TAG_REQ ... ptr_valid=0 tag_write=0` / `TAG_MISS`。
4. 随后执行 `0x8030d073`（`csrrwi zero, 0x803, 1`）开启检查，紧接着函数序言 `addi sp, sp, -frame` 后第一条栈写 `sw` 立即触发 `CAUSE`、`AT_STOP rs1=2 tag=0 bnb_ok=1`、`BLOCK req=0 we=0`，并由 `diag.v:172` 调用 `$finish` 立即终止。

| 程序 | `csrrwi 0x803,1` PC | 序言栈调整 | 首个被拒 PC | 机器码与精确指令（`disasm.log` 行号） | 实算目标地址 | `rs1` / `tag` | `req` / `we` | 终止时间（`diag.log`） | 备注（纠偏历史笔误） |
| --- | :---: | --- | :---: | --- | :---: | :---: | :---: | --- | --- |
| `mb_01_crc32` | `0x0f4` | `0x0fc: addi sp,sp,-16` | `0x104` | `00f12223` `sw a5,4(sp)`（`L77`） | `0x2000ffe4` | `x2` / `0` | `0` / `0` | `$finish @ 23105000 ps`（1325 slots） | 与历史记录一致 |
| `mb_02_aes_enc` | `0x448` | `0x450: addi sp,sp,-64` | `0x458` | `00e12023` `sw a4,0(sp)`（`L292`） | `0x2000ffb0` | `x2` / `0` | `0` / `0` | `$finish @ 6035000 ps`（350 slots） | 与历史记录一致 |
| `mb_17_dijkstra` | `0x260` | `0x264: addi sp,sp,-48` | `0x270` | `02112623` **`sw ra,44(sp)`**（`L170`） | `0x2000ffec` | `x2` / `0` | `0` / `0` | `$finish @ 76975000 ps`（4406 slots） | **纠偏**：历史文档误记为 `sw ra,32(sp)`，实为 `44(sp)` |
| `sp_02_mcf` | `0x118` | `0x11c: addi sp,sp,-96` | `0x12c` | `04812e23` **`sw s0,92(sp)`**（`L87`） | `0x2000ffec` | `x2` / `0` | `0` / `0` | `$finish @ 29455000 ps`（1691 slots） | **纠偏**：历史文档误记为 `sw s0,88(sp)`，实为 `92(sp)` |
| `sp_06_libquantum` | `0x2f0` | `0x2f4: addi sp,sp,-48` | `0x300` | `01312e23` **`sw s3,28(sp)`**（`L208`） | `0x2000ffdc` | `x2` / `0` | `0` / `0` | `$finish @ 9665000 ps`（557 slots） | **纠偏**：历史文档误记为 `sw s3,16(sp)`，实为 `28(sp)` |

---

### 1.3 `R15_0_1` 原型与作者仓库 `CY3\Public\SEHTAG-main` 静态审计与下阶段修复建议

1. **作者公开启动代码（`CY3\Public\SEHTAG-main`）**：
   - `test/start.S`（49 行）：仅设置 `gp`、`sp`，复制 `.data`、清 `.bss`，调用 `_init` 与 `main`。
   - `test/lib/init.c`（13 行）：仅写 `mtvec` 与清 `mstatus.MIE`。
   - `rtl/core/csr_reg.v:91,122-124`：复位时 `safety_ctrl <= 32'h0`，写入 `CSR_SAFETY_CTRL (0x803)` 无任何硬件锁定（lock）机制，软件可随时写回 `0`。
   - 结论（实证）：已核对的公开启动文件中**不包含**栈/静态区对象登记、启用及锁定序列。
2. **`R15_0_1/rtl` 真实开关来源、`BASE_MODE` 与双检查路径分叉**：
   - **开关与复位**：`csr_reg.v:65,91,122-124` 同作者原版，`safety_check_en_o = safety_ctrl[0]` 复位为 `0`，**无锁定逻辑**。
   - **路径 1（旧 EX 标签路径，`ex.v:209-270`）**：受 `safety_check_en_i`（CSR 0x803 bit 0）门控，检查 `reg1_tag_i == TagEnable` 与 `bnb_check_valid_i`。**注意**：即便编译定义了 `BASE_MODE`，`ex.v` 中该路径仍在，仅因 `safety_ctrl` 复位为 0 且程序不写 `0x803` 而关闭。
   - **路径 2（扩展 HAT/MetaCache 路径，`tinyriscv.v:1257-1446`）**：由编译宏 `BASE_MODE` 门控（`BASE_MODE` 定义时 `hat_enable=0, reject=0`）。**未定义 `BASE_MODE` 时**：`checked_access = is_ls && (has_pid[source_reg] || heap_address)`（`L1360`）与 `reject = checked_access && !mc_stall && (reason != 4'h0)`（`L1414`）**完全未受 `safety_check_en`（CSR 0x803）门控**！且 `heap_address`（`L1359`）仅覆盖 `0x20000000 .. 0x20000000 + (HAT_ENTRIES << HAT_POOL_SHIFT)`（默认 256×64 B = 16 KiB，`0x20000000..0x20003FFF`），非堆区且无 `has_pid` 的访存会被直接放行。
3. **旧 `start.S`、`security_smoke.dis`、`tb_security_smoke.v` 静态缺陷（留待下一阶段修复，本轮未改原件）**：
   - **缺陷 1（缺开关与读回）**：`start.S`（20 行）与 `security_smoke.dis`（`0x0..0x40`）全程无 `CSR 0x803` 写入、读回与锁定验证。
   - **缺陷 2（取指 PC 终点判定不可靠）**：`tb_security_smoke.v:65` 以取指级 `dut.pc_pc_o == 32'h30` 判 PASS，易受预取/冲刷干扰，且未显式识别 `0x34 <fail>` 失败分支。
   - **缺陷 3（越界目标 RAM 漏核）**：`start.S` 合法写为 `0x18: sw t0, -4(sp)`（`0x2000003c` = `ram[15]`），越界写为 `0x24: sw t0, 0(sp)`（`0x20000040` = **`ram[16]`**）。但 `tb_security_smoke.v:66` 仅核查 `u_ram._ram[15] === 32'h12345678`，**完全未核查越界目标 `u_ram._ram[16]` 是否保持 `0`**, 也未核查 `fault_pc_o == 32'h24`。
   - **下阶段修复建议**（供第二阶段实施）：
     1. 统一保护开关与锁定机制：在独立 RTL 副本中为 `CSR 0x803` 增加写一次锁定 bit（并标注本组修改），明确 `safety_check_en` 对扩展 HAT 路径与旧 EX 路径的协同/门控关系，避免双路径脱节。
     2. 修正最小诊断固件与 TB：在 `start.S` 中加入 `CSR 0x803` 写入/读回与提交级完成邮箱；TB 改为以提交级完成标志判终点、显式捕获 `fail` 分支并报错、同时断言 `fault_pc_o == <oob_pc>`、`m0_req==0 && m0_we==0` 及越界目标槽 `u_ram._ram[16] === 32'h0`（无内存副作用）。
     3. 规划受保护地址映射：针对 S14（32 KiB 输入）与 CRC32 等基准，解决默认 16 KiB HAT 池覆盖不足问题，明确栈/静态/堆/输入/输出/邮箱的对象登记与指针身份传播规则。

---

## 二、任务 B：Vivado XSim 运行环境修复与双目录纯时钟独立验证

### 2.1 R14C 成功现场 vs R15 原失败现场对比

| 对比维度 | R14C 成功现场（`D:\sim\R14C`） | R15 原失败现场（`C:\Users\24796\Documents\组\R15\R15_0_1`） | 本轮修复后新入口（`D:\sim\R15_env\20261225_195500`） |
| --- | --- | --- | --- |
| 工作目录 | `D:/sim/R14C/work/formal/runs/S14_T2`（**纯 ASCII 短路径，D 盘**） | `C:/Users/24796/Documents/组/R15/R15_0_1`（**含非 ASCII 中文 `组`，C 盘**） | `D:/sim/R15_env/20261225_195500/run1` 与 `run2`（**纯 ASCII 短路径，D 盘**） |
| 工具入口 | 官方 `D:\Xilinx\Vivado\2022.2\bin\*.bat` | `xsim.bat` 挂起；直接调 unwrapped `xsim.exe` 报 `RDI_DATADIR` 缺失或签名校验错 `-2146885629` | `call "D:\Xilinx\Vivado\2022.2\settings64.bat"` + 官方 `bin\xvlog.bat`/`xelab.bat`/`xsim.bat` |
| 临时目录 | `TEMP`/`TMP`/`TMPDIR` 指向工作目录 `tmp` | 未见进程级 `TEMP/TMP` 隔离至 D 盘纯 ASCII 目录 | 进程级 `TEMP`/`TMP`/`TMPDIR`/`XILINX_LOCAL_USER_DATA` 指向本目录 `tmp` |
| `xsim.log` 表现 | `Time resolution is 1 ps` → `run -all` → `$finish` → `exit` | 停在 `# xsim {CLOCKPROBE} -autoloadwcfg -runall`，**连 `Time resolution is 1 ps` 都未输出** | 两次均完整输出 `Time resolution is 1 ps` → `CLOCK_PROBE_PASS edges=10 time=95000` → `$finish @ 95 ns` → `exit` |

> **诚实根因口径**：新官方 D 盘纯 ASCII 入口已双次稳定复现通过；按本轮任务要求未在原中文路径 `R15_0_1` 内改动或重跑，因此原路径 `xsim.bat` 挂起未在原目录单变量拆解（高度疑似非 ASCII 中文路径 `组` 或缺少 `settings64.bat`/临时目录隔离所致；直接调 unwrapped `xsim.exe` 失败已确证为签名校验 `-2146885629` 与 `RDI_DATADIR` 缺失）。

### 2.2 工具版本与原件哈希校验

- **工具路径**：`D:\Xilinx\Vivado\2022.2\bin\xvlog.bat`、`xelab.bat`、`xsim.bat`（由 `D:\Xilinx\Vivado\2022.2\settings64.bat` 初始化）
- **版本**：`Vivado Simulator v2022.2`（`SW Build 3671981 on Fri Oct 14 05:00:03 MDT 2022`）
- **原件 `tb_clock_probe.v` SHA-256**：`E2556040153E64CC06CECDF4DE76208E8D8743ACD9AF7E343E8C642AE35AC400`（`run1` 与 `run2` 副本逐字节一致）

### 2.3 两次独立纯时钟仿真验证结果

| 运行目录 | `RC_SETTINGS64` | `RC_XVLOG` | `RC_XELAB` | `RC_XSIM` | 总退出码 | 耗时 | 关键输出 | 判定 |
| --- | :---: | :---: | :---: | :---: | :---: | ---: | --- | :---: |
| `D:\sim\R15_env\20261225_195500\run1` | `0` | `0` | `0` | `0` | `0` | `17.48 s` | `CLOCK_PROBE_PASS edges=10 time=95000`（`1 ps` 分辨率 = `95 ns`），`$finish called at time : 95 ns : File ".../run1/tb_clock_probe.v" Line 10` | **PASS** |
| `D:\sim\R15_env\20261225_195500\run2` | `0` | `0` | `0` | `0` | `0` | `15.06 s` | `CLOCK_PROBE_PASS edges=10 time=95000`（`1 ps` 分辨率 = `95 ns`），`$finish called at time : 95 ns : File ".../run2/tb_clock_probe.v" Line 10` | **PASS** |

**环境验证结论**：**PASS（两次独立干净目录可复现通过）**。可复用启动脚本已归档为 `xsim_env/run_clock_probe.cmd`。

---

## 三、归档清单与下一阶段建议

- **本轮归档目录**：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\20_R15防护环境恢复\runs\20261225_195500\`
  - `01_R15第一阶段历史审计与XSim环境修复报告.md`
  - `02_历史证据总表.csv`
  - `xsim_env/run_clock_probe.cmd`、`xsim_env/tb_clock_probe.v`
  - `xsim_env/run1/*`、`xsim_env/run2/*`（两次独立成功全套日志）
  - `xsim_env/failed_baseline/*`（`R15_0_1` 原失败现场只读副本）
  - `SHA256SUMS.txt`（全量文件逐字节校验清单）
- **晚间 / 下一阶段建议（待用户另行下发指令后启动）**：
  1. 统一所有 R15 仿真工作区至 `D:\sim\R15\<run_id>` 纯 ASCII 路径，全面复用本轮验证通过的 `settings64.bat` + 官方 `bin\*.bat` + 进程级 D 盘 `tmp` 模板。
  2. 先在独立副本中补齐 `tb_hat_unit.v`（8 项 HAT 诊断）与修复版 `security_smoke`（加入 `CSR 0x803` 开关/锁定/读回、提交级完成邮箱、`fail` 分支检测、越界目标 `ram[16]` 零副作用断言）。
  3. 仅在最小受保护启动与覆盖门禁 100% 通过后，再进入 CRC32 C2 与 Stringsearch S14（注意 32 KiB 输入 vs 默认 16 KiB HAT 池布局问题）的 BASE / SEHTAG 全量配对。
