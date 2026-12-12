# Table XII 从零开始一键复测说明

## 1. 环境依赖
- 操作系统：Windows 10/11（PowerShell）
- Verilog 仿真器：`D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe` 与 `vvp.exe`（Icarus Verilog v12）
- Python 环境：Python 3.10+（需安装 `matplotlib`、`numpy`、`scipy`、`pandas`、`pypdf`）
- 只读开源参考仓库：`D:\project\RISCV-63300\三方测试\Repo_Fanglongrui`（全程零修改）
- **零实物芯片依赖**：无需连接 CY63300 开发板或启动 OpenOCD。

## 2. 一键全量复现命令
```powershell
python -B -u "D:\project\RISCV-63300\_analysis\table_xii_hat_capacity_repro\16_一键复测脚本与说明\run_table_xii_repro.py"
```
全流程自动顺序执行：
1. Phase 1：原版 V0 连续 40 次分配与 32 对象上限验证（输出 `03_原始RTL容量验证/`）；
2. Phase 2–3 & 9：构建 V1–V4 与补丁、软件模型自检、64/128/256/512 四档功能与满表/隔离恢复测试（输出 `04_参数化RTL与修改补丁/`、`05_软件参考模型/`、`09_满容量与恢复测试/`）；
3. Phase 5：统一 64 对象工作集四档 Lookup 仿真（输出 `06_Lookup查询实验/`）；
4. Phase 6–8：16 组占用率主实验（连续前占 + 5 种子 16,000 次随机 + 256 项 4×10,000 次扩展 + 9 种空闲分布与真实生命周期）（输出 `07_`、`08_`、`10_`）；
5. Phase 11–12：独立数学一致性审计与 15 项单变量对照（含 256@50% 100,000 次样本收敛测试）（输出 `11_`、`12_`）；
6. Phase 13–14：自动绘制 7 张 PNG+SVG 论文对照图，并在隔离临时目录执行 20 项独立复核与原仓库只读校验（输出 `13_`、`14_`）。

## 3. 注意事项
- Icarus Verilog 在 Windows 下对 `$readmemh`/`$dumpfile` 的中文路径不支持，所有脚本均自动将仿真临时输入/VCD 写至纯 ASCII 的 `build/` 目录再复制回对应中文归档目录。
- 校验完整性请核对 `16_一键复测脚本与说明/SHA256校验清单.json`。
