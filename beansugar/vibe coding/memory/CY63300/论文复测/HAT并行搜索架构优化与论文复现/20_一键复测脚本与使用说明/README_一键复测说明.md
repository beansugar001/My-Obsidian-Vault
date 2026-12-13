# CY63300 / SEHTAG HAT 并行搜索架构优化一键复测说明

## 1. 本地工具链
- **Icarus Verilog v12.0**：`D:\project\tools\iverilog-msys2-v12\ucrt64\bin\{iverilog,vvp}.exe`
- **RISC-V GCC 8.3.0**：`D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe`
- **Intel/Altera Quartus II 64-Bit 13.1.0**：`D:\quartus\quartus\bin64\{quartus_map,quartus_fit,quartus_sta}.exe`（Cyclone V `5CSEMA5F31C6`）
- **Python 3.10+**（含 `matplotlib`、`numpy`）

## 2. 一键全量复现
```powershell
python -B "D:\project\RISCV-63300\_analysis\hat_parallel_search_repro\20_一键复测脚本与使用说明\run_hat_parallel_repro.py"
```

## 3. 快速 15 项独立复核（约 10 秒）
```powershell
python -B "D:\project\RISCV-63300\_analysis\hat_parallel_search_repro\17_独立证据复核\independent_audit_parallel.py"
```

## 4. 20 目录归档结构
- `01_论文原文与架构依据`：PDF 原文 Table XI/XII/IV/X 核对与 10 项串行瓶颈审计表
- `02_历史串行基线`：只读 V0 原仓复制、参数化核心 `hat_core_param.v` 与 `hat_v1_serial.v`
- `03_统一软件参考模型`：`hat_ref_model.py`（支持 lowest-index 与 FIFO free-list 双策略）
- `04_分组并行搜索` ～ `09_对象ID直接索引`：`V2–V7` 独立参数化 Verilog 模块
- `10_完整CPU集成`：完整 CPU 集成 RTL、`V8` 组合模块与 `parallel_cpu_oid.patch.diff`
- `11_TableIV指令延迟复测`：126 项主实验 + 120 项 20 种子随机近满日志与 VCD
- `12_TableX隔离队列复测`：三阶段 20 轮完整 CPU 并行对照数据
- `13_TableXII容量复测`：484 组（4 容量 × 16 占用率 × 8 布局 × 6 查询轨迹）完整 CSV/JSON
- `14_TableXI资源与时序`：Quartus II 13.1 Cyclone V 28nm 29 组真实综合/布线/STA 报告
- `15_随机压力与功能回归`：22 项功能 + 50 组 5 种子差分压测（325,000 步零分歧）与 VCD
- `16_单变量误差分析`：物理耗时（`cycles/Fmax`）与汇总分析
- `17_独立证据复核`：15 项独立证据复核报告与 JSON
- `18_论文对照图表`：5 张高分辨率中文对照图（PNG + SVG）
- `19_最终中文实验报告`：完整 9 表中文实验报告
- `20_一键复测脚本与使用说明`：本说明、一键脚本与 `SHA256校验清单.json`
