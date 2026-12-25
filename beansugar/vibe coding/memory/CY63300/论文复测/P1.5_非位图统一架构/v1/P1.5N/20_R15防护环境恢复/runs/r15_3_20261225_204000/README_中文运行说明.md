# CY63300 / SEHTAG R15.3 防护功能与独立覆盖验证包｜中文运行说明

## 目录结构（源码与回传一致）
- `rtl/`：冻结的 256 项非位图 HAT + 统一 SEHTAG 整核 RTL
- `fw/`：裸机测试源码（`fw_core_matrix.S`、`fw_s14_layout.S`、`fw_coexist.S`、`board.ld`）及编译产物 `fw/out/`
- `tb/`：通用事务级测试台 `tb_r15_verify.v`
- `runs/`：6 组 Vivado XSim 仿真日志、波形 `wave.vcd`、逐笔对比 `tx_compare.csv`、覆盖汇总 `coverage_summary.csv` 与反例自检 `h_selftest/`

## 三条一键命令（均使用相对路径）
1. **全新构建 + 6 组 XSim 仿真 + 三路独立验收**：
   ```cmd
   run_all.cmd
   ```
2. **只读离线复核（校验 SHA256SUMS.txt + 三路独立参考模型与 12 类反例）**：
   ```cmd
   verify_only.cmd
   ```
3. **打包回传 ZIP 与 SHA256SUMS.txt**：
   ```cmd
   pack_return.cmd
   ```

## 环境要求
- Vivado 2022.2（默认 `D:\Xilinx\Vivado\2022.2`，可通过 `VIVADO_ROOT` 覆盖）
- xPack RISC-V GCC 8.3.0（默认 `D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin`，可通过 `RISCV_GCC_BIN` 覆盖）
- Python 3.8+（默认 `D:\python\python.exe` 或 PATH 中 `python`）
- 请解压至纯 ASCII 短路径（如 `D:\sim\R15_clean`）运行。
