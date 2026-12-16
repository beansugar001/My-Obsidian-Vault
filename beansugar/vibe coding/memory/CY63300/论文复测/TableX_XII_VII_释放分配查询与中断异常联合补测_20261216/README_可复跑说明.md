# 可复跑说明｜Table X / XII / VII 联合补测（2026-12-16）

## 1. 环境与工具版本
- 仿真器：`D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe` & `vvp.exe`（Icarus Verilog 12.0；本机未安装 Verilator）
- 交叉编译器：`D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe`（GCC 8.3.0）
- Python：`D:\python\python.exe -B`（Python 3.10.7，禁用 `.pyc`）
- 工作目录：`D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\`
- 只读原仓：`D:\project\RISCV-63300\三方测试\Repo_Fanglongrui`（严禁修改）

## 2. 一键复跑命令
```powershell
# 1. Table X 整核 4 架构 x 1,000 轮（40,000 笔，约 2 分钟）
D:\python\python.exe -B D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\02_table_x\run_table_x_fullcpu.py

# 2. Table XII 整核 16 格分配（3 架构 x 16,000 + 连续/聚集/满容量/零预置核验，约 2 分钟）
D:\python\python.exe -B D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\03_table_xii\run_table_xii_alloc_fullcpu.py

# 3. Table XII 整核 4 档查询（100 组仿真：历史 + 10 种子冷热 + 4 轨迹，约 2 分钟）
D:\python\python.exe -B D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\03_table_xii\run_table_xii_lookup_fullcpu.py

# 4. Table VII 7 类异常 x 3 处理程序 + VCD + P=100k 吞吐探测（约 2.5 分钟）
D:\python\python.exe -B D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\04_table_vii\run_table7_smoke_and_faults.py

# 5. Table VII 10 行正式 P=100,000（N=25，约 11 分钟）与加速对照 P=200+/-35（N=10,000，约 8 分钟）
D:\python\python.exe -B D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\04_table_vii\run_table7_long_9rows.py --mode formal --formal-irqs 25 --workers 10
D:\python\python.exe -B D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\04_table_vii\run_table7_long_9rows.py --mode accel --accel-irqs 10000 --accel-period 200 --accel-jitter 35 --workers 10

# 6. 独立只读复核（从原始日志与逐笔 CSV 重算全部指标并检验原仓零改动）
D:\python\python.exe -B D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\05_independent_audit\audit_joint_t10_t12_t7.py
```
