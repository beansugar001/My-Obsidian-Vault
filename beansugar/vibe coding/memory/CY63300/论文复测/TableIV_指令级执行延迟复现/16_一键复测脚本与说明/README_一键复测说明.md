# SEHTAG 论文 Table IV 一键复测说明

## 1. 环境依赖
- **Python**: 3.10+（含 `matplotlib`、`numpy`）
- **Icarus Verilog**: v12.0（`D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe` 与 `vvp.exe`）
- **RISC-V 工具链**: `xpack-riscv-none-embed-gcc-8.3.0-2.3`（`riscv-none-embed-gcc.exe`、`objcopy.exe`、`objdump.exe`）
- **只读原始仓库**: `D:\project\RISCV-63300\三方测试\Repo_Fanglongrui`（脚本绝不修改原仓库任何文件）

## 2. 一键全量复现命令
```powershell
python -B "D:\project\RISCV-63300\_analysis\table_iv_instruction_latency\16_一键复测脚本与说明\run_table_iv_repro.py"
```
说明：完整运行包含 `100,000` 次满规模 `LDMeta/hit`、`Checked LW/SW hit`、`99,999` 次 `LDMeta/miss`、`Checked LW/SW miss` 及 `140` 次 20 轮重复实验，Icarus Verilog 总耗时约 20–25 分钟。

## 3. 仅快速独立复核（约 15 秒）
```powershell
python -B "D:\project\RISCV-63300\_analysis\table_iv_instruction_latency\13_独立复核\independent_audit_table_iv.py"
```
自动完成全部 13 项核查（含 69 份日志独立重算、10 份 VCD 波形跳变验证、防作弊静态扫描、4 项隔离临时目录重跑、Table X 整核回归、负向变异测试、原仓与历史归档 SHA-256 零篡改核验）。

## 4. 16 目录归档结构
- `01_论文原文与实验要求`：环境审计、覆盖矩阵
- `02_历史实验复核`：Table X 整核基线复跑日志
- `03_原始RTL基线`：原版 V0 `tinyriscv.v` 基线测试台与日志
- `04_BASE实验`：全部 BASE 自由链表与普通访存汇编、反汇编、ELF 与原始日志
- `05_SEHTAG实验`：统一基准生成与执行脚本 `run_table_iv_benchmarks.py`
- `06_完整CPU集成`：25 份完整 CPU 修订 RTL、统一补丁 `table_iv_cpu.patch.diff` 与测试台 `tb_table_iv_cpu.v`
- `07_内存分配与释放`：`halloc/hfree/near-full/double-free` 源码、日志与 VCD 波形
- `08_MetaCache与LDMeta`：`LDMeta hit/miss` 源码、日志与 VCD 波形
- `09_受检访存与异常检测`：`Checked LW/SW hit/miss` 与 `Bounds/UAF` 源码、日志与 VCD 波形
- `10_空循环及安全停顿统计`：主实验总表 `table_iv_all_runs.{csv,json}`
- `11_单变量对照实验`：15 项单变量脚本、20 轮重复数据及 Table X 回归前后证据
- `12_数学一致性与误差分析`：统计汇总与数学一致性审计脚本及 JSON
- `13_独立复核`：13 项独立复核脚本、JSON 与中文报告
- `14_论文对照图表`：4 张高分辨率中文对照图（PNG + SVG）与绘图脚本
- `15_最终实验报告`：完整 8 表中文实验报告
- `16_一键复测脚本与说明`：本说明、一键脚本与 `SHA256校验清单.json`
