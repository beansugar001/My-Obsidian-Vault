# Table IV 计量字段字典（P1.5N R4）

本字典基于冻结测试台 `engine/common/tb_core.v` 与固件 `engine/table04/fw_t4.c` 逐信号核对。

| 输出字段 | 适用行与配置 | 源码实际信号 / 公式 | 起止边沿与是否含结束拍 | 分母 | 缺失/不适用取值 |
|---|---|---|---|---|---|
| `net`（软件净周期） | 全部 10 行（BASE 与 SEHTAG） | `fw_t4.c` 软件 `rdcycle()`：单段 `(mbox0 - mbox1) / mbox2`；R8–R10 两段 `0.5 * (net_r0 + net_r1)` | 仅包裹定时区软件循环，扣除同构空循环 `mbox1`；正式门槛每段 `mbox2 >= 100,000` | `mbox2`（精确分数保留 `net_num / net_den`） | 任一必填字段缺失/`x`/`z`/越界即判 `FAIL`，不出数值 |
| `extra`（相对 BASE 增量） | R1–R4、R8–R9（同场景双侧 `PASS`） | `SEHTAG_net - BASE_net`（精确 `Fraction` 相减） | 同场景同口径配对 | 同上 | R5/R6/R7/R10 无 BASE 填 `N/A`；任一侧未通过留空；负差原样保留 |
| `ex_lat`（独立硬件执行段周期） | 仅 SEHTAG R1–R3（`d_alloc_ex / d_alloc`）、R4（`d_free_ex / d_free`） | `tb_core.v:377,389`: `cnt_{alloc,free}_ex_sum += (cyc - op_st_cyc + 1)` | 起点 `dut.start` 所在拍，终点 `dut.finish_op` 所在拍，**含结束拍（+1）** | `d_alloc`（R1–R3）/ `d_free`（R4），要求 `> 0` | BASE 及 SEHTAG R5–R10 无独立硬件执行段计数器：JSON `null`、CSV `N/A`（附 `ex_lat_reason`） |
| `stall_first_hit_ex` | 仅 SEHTAG R1–R3（`d_alloc_first_ex / d_alloc_hit`）、R4（`d_free_first_ex / d_free_hit`） | `tb_core.v:380,392`: `fin_hit_cyc - op_st_cyc`（首次命中信号 `alloc_g0_hit_now` / `alloc_srch_hit_now` / `free_hit_now`） | 起点 `dut.start`，终点首次命中拍，**不含命中拍后提交** | `d_alloc_hit` / `d_free_hit`，要求 `> 0`（绝不用 `max(1, ...)`） | R5–R10、BASE 或命中数为 0 时：JSON `null`、CSV `N/A` |
| `stall_op_freeze` | SEHTAG 全部 10 行 | R1–R3 `d_alloc_sec / d_alloc`（`dut.alloc_ex && !dut.finish_op`）；R4 `d_free_sec / d_free`（`dut.free_ex && !dut.finish_op`）；R5–R10 `d_sec_stall / mbox2`（`hat_stall_w \|\| mc_stall_w`） | 仅统计该操作实际冻结拍，**不含 `finish_op` 当拍** | `d_alloc` / `d_free` / `mbox2` | BASE：JSON `null`、CSV `N/A` |
| `stall_csr7c3_window_proxy` | SEHTAG 全部 10 行 | `tb_core.v:472`: `(dut.sec_stall_cnt - s_csr_7c3) / mbox2` | 整段 `MARK_START` 到 `MARK_END` 窗口内 CSR `0x7C3` 增量（R1–R4 含配套释放，不得当作单次分配停顿） | `mbox2`（两段等权平均） | BASE：JSON `null`、CSV `N/A` |
