# 第一轮 Table X 实验完整复核与测试台 10 项质量审查

## 1. 历史文件完整性与基线复跑结论
- **Round 1 归档目录**：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableX_隔离队列与内存重用复现`
- **SHA-256 校验**：`46 / 46` 个文件全部逐字节校验通过（`0` 损坏、`0` 缺失）。
- **独立目录基线复跑结果**（零修改原仓与第一轮文件）：
  - 原版只读 RTL (`Repo_Fanglongrui/rtl/core/mcu_memory_security.v`)：`total=19, pass=13, fail=6`（与第一轮完全一致）。
  - 历史修订版 Rev3 (`rev3_clear_df_cache_on_realloc/mcu_memory_security.v`)：`total=19, pass=19, fail=0`（与第一轮完全一致）。
- **版本谱系（均已记录 SHA-256 于 `toolchain_and_phase1_audit.json`）**：
  - `V0`：只读原仓 `Repo_Fanglongrui/rtl/core/mcu_memory_security.v`（及原版 `memory_security_instruction_handler.v`、`bnbcache.v`、`tcu.v`、`ex.v`、`tinyriscv.v`）。
  - `Rev1`：仅修 `SEARCH` 禁止分配 `MEM_QUARANTINE` 槽位。
  - `Rev2`：`Rev1` + 修 `FREE` 隔离期保持位图置位、满队淘汰队头置 `MEM_FREED` 并清位图。
  - `Rev3`：`Rev2` + 修 `ALLOCATE` 重分配时清除 `last_freed_addrs` 残留地址（消除合法再释放假 Double Free）。
  - `Rev4`：修 `memory_security_instruction_handler.v` 在 `WAIT_RESULT` 单拍拉低 `security_enable_o` 并响应 `security_error_i`（消除幽灵二次分配与出错永久死锁）。

## 2. 第一轮测试台 (`tb_table_x_suite.v`) 10 项严格审查清单

| 审查项 | 第一轮是否存在该问题 | 精确位置与证据 | 第二轮整改措施 |
|---|---|---|---|
| 1. 仅检查状态变化，未检查实际访问结果 | **存在（严重）** | `tb_table_x_suite.v:266-275, 336-340` 仅读 `ptr_gen_o` 线网并打印注释，未发起 8+1 次 UAF 访问与旧别名 `GEN_MISMATCH` 访问 | 接入真实 `tcu + bnbcache + ex + 32-bit SRAM`，实测全部 8+1 次 UAF 与重用后旧别名读/写 |
| 2. 仅检查返回码，未检查目标内存 | **存在（严重）** | `tb_table_x_suite.v` 无任何 SRAM 存储模型，无法验证非法写入是否被抑制 | 新增真实字节/字级 SRAM 模型，每次非法写入前后逐字比对哨兵值与新对象数据完整性 |
| 3. 测试台直接生成预期结果 | 未发现 | 所有返回地址与状态均来自 DUT | 保持严格由 DUT 产生，并增加 Phase 9 合成故障注入负验证断言有效性 |
| 4. 读取未知值 X/Z 仍判定通过 | **存在（中度）** | `tb_table_x_suite.v` 用 `==` 而非 `===` 且未做 `^sig === 1'bx` 全局监控 | 第二轮测试台全信号强制检查 `X/Z`，出现任何未知态直接 `FAIL` |
| 5. 错误信号非真实硬件路径产生 | 部分存在（缺代际路径） | `ERR_USE_AFTER_FREE` 来自真实 HAT，但 `ERR_GEN_MISMATCH` 在第一轮从未由任何硬件路径产生 | 同时实测原仓真实 `bnbcache.v:340-344` 与本轮 Rev5 Eq.9 `ERR_GEN_MISMATCH (0xC)` 硬件路径 |
| 6. 复位不完整造成历史状态污染 | 存在轻微隐患（V0） | 原版 V0 `!rst_n` 未清 `mem_alloc_status_reg`；TB 每次子实验均 `hard_reset()` 260 拍 | 第二轮显式核查复位后所有内部数组、指针与计数器清零 |
| 7. 等待超时误判为通过 | 未发现 | `while (!valid_o && !error_o && lat < 400)` 后检查 `ok==1'b1`，超时则 `ok==0` 失败 | 显式增设 `timeout_flag` 计数，任何超时直接记 `TIMEOUT/FAIL` |
| 8. 多功能共用判断条件导致漏检 | 存在（轻微） | `E1_alloc10_all_unique_valid` 仅测首尾 `A[0]/A[9]` 和位图，未逐一验 `A[0..8]` 两两无重叠 | 第二轮逐对检查 `A[i]` 与 `A[j]` 区间无重叠及逐个对象元数据 |
| 9. 直接修改内部寄存器代替正常操作 | 未发现 | 第一轮全程通过 `enable_i` 端口驱动 | 第二轮保持 100% 端口驱动（除代际回绕测试外显式注明） |
| 10. 软件模型照抄 RTL 缺陷 | 未发现（模型正确） | `quarantine_ref_model.py` 严格按论文实现，成功抓出 V0 30/56 步分歧；但模型缺少真实内存读写建模 | 第二轮升级为 `table_x_ref_model_v2.py`，内置真实堆内存数组、读写权限（Eq.9）与提交抑制 |
