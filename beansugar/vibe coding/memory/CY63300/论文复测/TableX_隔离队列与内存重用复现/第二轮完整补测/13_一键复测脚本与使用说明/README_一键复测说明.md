# Table X 第二轮完整补测 — 从零开始一键复测说明

## 1. 环境依赖
- 操作系统：Windows 10/11（PowerShell）
- Verilog 仿真器：`D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe` 与 `vvp.exe`（Icarus Verilog v12）
- Python 3.10+（`matplotlib`、`numpy`）
- 只读开源仓库：`D:\project\RISCV-63300\三方测试\Repo_Fanglongrui`（全程零修改）
- **零实物芯片依赖**：全程离线软件模型与 RTL 仿真，无需连接 CY63300 开发板或 OpenOCD。

## 2. 一键全量复测命令
```powershell
python -B -u "D:\project\RISCV-63300\_analysis\table_x_round2\13_一键复测脚本与使用说明\run_table_x_round2.py"
```
自动顺序完成：第一轮 46 项哈希复核与基线复跑 → 软件参考模型 V2 → 构建 Rev5a/Rev5b 与补丁 → 实验 A–E（9×16 B 对象 + 8+1 次 UAF + 重用后 `GEN_MISMATCH` + 真实 SRAM 写入抑制）→ 9 类边界/回绕/5 种子×1,000 次随机差分压测 → 20/100/1,000 轮三阶段延迟与 11 项单变量对照 → 3 张 PNG+SVG 图表 → 16 项独立复核与合成故障注入负验证 → 总报告、SHA-256 清单与 Obsidian 归档镜像。
