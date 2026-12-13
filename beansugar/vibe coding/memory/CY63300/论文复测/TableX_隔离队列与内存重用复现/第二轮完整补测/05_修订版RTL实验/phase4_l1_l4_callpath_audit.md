# 阶段四：硬件调用路径完整性检查（L1 / L2 / L3 / L4 分层审计）

> 严格遵守“不得用低层级模块通过的结果代替高层级功能验收”原则。所有行号均核对自只读原仓 `D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core\`。

## 1. 七大核心模块与信号路径逐项核查

| 序号 | 检查模块 / 路径 | 原始仓库源码文件与行号 | 实际连通性与功能核查结论 |
|---:|---|---|---|
| 1 | 独立 HAT 模块 (`mcu_memory_security`) | `mcu_memory_security.v:4-520` | 存在 `hat_table[255:0]`、`quarantine_queue[7:0]`、`last_freed_addrs[3:0]`、`ptr_alloc_count[255:0]`；但原版存在释放即清位图(`L388`)、`SEARCH` 抢占隔离槽(`L289-301`)、满队淘汰不改 HAT 状态(`L404-408`)、重分配不清 `last_freed_addrs`(`L311-355`)、`OP_VALIDATE_PTR` 缺 `ptr_gen_i` 端口（全仓零处引用 `defines.v:247` `ERR_GEN_MISMATCH`）及 `IDLE` 不清 `error_type_o`(`L246`)。 |
| 2 | 安全指令处理模块 (`memory_security_instruction_handler`) | `memory_security_instruction_handler.v:3-208` | 原版 `WAIT_RESULT`(`L163-194`) 不单拍拉低 `security_enable_o`（导致幽灵二次分配）且不响应 `security_error_i`（Double Free 触发永久死锁）；**且整个 `tinyriscv.v` 中完全未例化该模块**！Rev4 修复了单拍脉冲与错误退出。 |
| 3 | 寄存器与元数据传递路径 (`bnbcache` / `MetaIndex`) | `bnbcache.v:65-128, 326-375` | `bnb_index[31:0]` 仅存 3-bit 槽号，**不保存 32-bit versioned PID**；`bnb_lookup_gen[7:0]` 仅在 8 项表内保存。**本轮新发现两处原版硬件 Bug**：① `bnbcache.v:109` 写入槽位时盲目 `bnb_lookup_gen[slot] <= +1`，第 9 对象 `A8` 复用槽 0 时将其代际误增至 2（而 HAT 为 1），触发假 `GEN_MISMATCH`；② `bnbcache.v:326` 为 1 拍寄存输出，导致旧别名非法写入在第 0 拍泄漏进 SRAM！ |
| 4 | 地址检查和代际检查模块 (`tcu` / `seu` / `bnbcache`) | `tcu.v:231-240`, `seu.v:321`, `bnbcache.v:340-344` | `u_hat.ptr_freed_o` 已组合接入 `tcu.v:233` 与 `seu.v:321`（实测证明 **8+1 次 UAF 在第 0 拍当拍拦截且 SRAM 零改写**）；`u_hat.ptr_gen_o` 已接入 `bnbcache.v:340-344`（实测证明原版 `bnbcache` 确实在第 1 拍拉低 `check_valid_o`，但因第 0 拍延迟而漏写 SRAM；Rev5b 改为当拍组合后实现零漏写）。 |
| 5 | CPU 顶层连接 (`tinyriscv.v`) | `tinyriscv.v:1240-1276` | `u_hat` 已例化，且 `ptr_query_en_i` 已接入 `LOAD/STORE/WRTAG/LDPTR`(`L1265-1269`)；**但 `L1272-1276` 写死 `assign hat_enable = 1'b0;`，`hat_operation/addr/size/tag` 全接 0**！故 CPU 指令流根本无法向 `u_hat` 发起任何 `halloc`/`hfree` 请求。 |
| 6 | 存储器事务完成路径 (`ex.v` → SRAM) | `ex.v:185-238, 661-740` | `ex.v:236-237` 用 `boundary_check_fail`（由 `bnb_check_valid_i==0` 或 `tcu_illegal_op_i==1` 组合驱动）当拍门控 `mem_we_o=0`、`mem_req_o=0`、`reg_we_o=0`。另核查发现 `ex.v:211-213` 在 `reg1_tag_i==1` 时将 `reg_wdata_o` 切向 `tcu_result_i`，属于原仓独立读路径缺陷（已如实记录，不影响 `mem_req_o`/`reg_we_o` 拦截与 `SW` 写入门控）。 |
| 7 | 异常信号及恢复路径 (`ex.v` → `mtvec`) | `ex.v:240-244` | `boundary_check_fail==1` 时当拍置 `jump_flag_o=1` 并跳转至 `csr_mtvec_i`（若为 0 则跳 `0x00000004`）；实测异常后 `ex` 下一拍执行正常对象 `A8` 与新 `A0(gen=2)` 均零残留正常恢复。 |

## 2. L1 – L4 分层独立验收表

| 层级 | 对象 / 范围 | 测试结果 | 能否替代高层 | 阻塞原因与原始证据 |
|---|---|---|---|---|
| **L1：软件参考模型** | `table_x_ref_model_v2.py`（Eq. 9 + 模拟 SRAM） | **PASS**（Exp A–E 全过；5,000 步随机差分与 Rev5a 0 分歧） | 不可 | 纯算法行为基线，严禁换算时钟周期 |
| **L2：独立 RTL 模块** | `V0` vs `Rev3` vs `Rev5a` (`mcu_memory_security`) | V0 `13/19`（`4,964/5,000` 分歧）；Rev3 `19/19`（缺 `ERR_GEN_MISMATCH`）；**Rev5a `18/18` 边界 + `0/5,000` 差分** | 不可 | 仅测独立模块 `T1` (`5.5 / 10 / 3` cyc)，不含封装与 CPU 流水线 |
| **L3：指令处理封装 + 真实访存执行路径** | `mcu_security_system` (Rev3/Rev5a+Rev4) + `bnbcache/tcu/ex/SRAM` | 原版封装 Double Free 死锁；Rev3+原版 `bnbcache` `48/51`（UAF 9/9 当拍拦，但 `GEN_MISMATCH` 1 拍漏写 SRAM）；**Rev5a+Rev5b+原版 `tcu/ex/SRAM` `51/51` PASS（零漏写）**；封装延迟 `T2` = `9.5 / 14 / 7` cyc | 不可 | 已证明执行级写抑制与封装无死锁，但未接入完整取指/译码/写回 CPU 顶层 |
| **L4：完整 CPU / SoC 集成** | `Repo_Fanglongrui/rtl/core/tinyriscv.v` | **受阻（BLOCKED）** | — | `tinyriscv.v:1272` 写死 `hat_enable = 1'b0` 且未例化 `memory_security_instruction_handler`，无法执行真实 RISC-V `halloc`/`hfree` 指令；`T3/T4` CPU 整指令周期不可直接实测 |
