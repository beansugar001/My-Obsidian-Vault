# CY63300 内存安全第 6 项「函数指针篡改 / 间接跳转劫持」实物测试归档索引

- **归档日期**：2026-11-30
- **样片信息**：CY63300 唯一样片（载板 `CJPCBT021-G`，晶圆品号 `A81000A00069`）
- **核心结论**：单页 512 B 诊断固件在独立干净冷启动后，单暂停窗口双读 132 B 邮箱 **13/13 项功能与一致性校验全部 PASS**（`entry = 0x00000000`）；实硅无防护 6a/6b 均 100% 劫持并改写 `handler`/`guard`，实硅软件基础 CFI 100% 拦截（3/3）且关键控制区零破坏；测后已强制恢复 V2C 基线（65,536 B SHA-256 与 2/2 调用返回基线全通过）。
- **关联门禁 1 归档**：[2026-11-30_CY63300_第6项_函数指针与间接跳转_离线门禁](../2026-11-30_CY63300_第6项_函数指针与间接跳转_离线门禁/CY63300_第6项_门禁1离线验证报告_20261130.md)

## 目录结构

| 路径 | 说明 |
|---|---|
| `CY63300_第6项_函数指针与间接跳转劫持_实物测试报告_20261130.md` | 第 6 项完整实物测试报告（含 `文件.docx` 全部必测与统一指标、四层证据对照、33 字邮箱逐字解码及异常周期观测说明） |
| `README_目录索引.md` | 本目录索引 |
| `SHA256校验清单.json` | 归档内全部文件的字节数与 SHA-256 指纹 |
| `归档核验结果.json` | 源目录到归档目录的逐文件字节一致性核验结果 |
| `gate1_build/` | 零改动复用的门禁 1 已验收构建（`manifest.json`、`candidate_page.bin`、`funcptr_cfi.S`、`tb_funcptr_cfi.sv`、`run_funcptr_cfi.py`、双 RTL 仿真日志与分析 JSON） |
| `board_run/` | 完整板测运行目录 `20261130_164214_003721` 的全量原始副本： |
| `board_run/preflight_flash/` & `preflight_baseline*` | 预检阶段 64 KiB V2C 原始快照与 V2C 调用返回基线证据 |
| `board_run/immediate_page_check/`、`erased/`、`programmed/`、`diagnostic_image/` | Page 0 擦除、编程与独立 64 KiB 全量读回校验日志及二进制 |
| `board_run/cold/` | 独立冷启动单窗口双读原始产物：`mailbox_a.bin`、`mailbox_b.bin`、`startup_page.bin`、`result.json`、`metrics.json`、`main.tcl`、`openocd.log` |
| `board_run/before_restore_flash/` & `board_run/restore/` | 恢复前 64 KiB 核查、V2C 第 0 页恢复、65,536 B 全量回读比对与 2/2 V2C 基线复测证据（`restore_completed.json`） |
