"""
P1.5N Stage 3 Builder:
Writes 00_先读我.txt, 10 Windows/Linux entry scripts (.cmd & .sh with exact CRLF/LF),
all 8 docs/*.md guides, SHA256SUMS.txt, and packages CY63300_P15N_SERVER_R1.zip.
"""
import hashlib, json, zipfile
from pathlib import Path

W = Path(r"D:\CY_SIM\P15N")
PKG = W / "staging" / "CY63300_P15N_SERVER_R1"
ZPATH = W / "CY63300_P15N_SERVER_R1.zip"

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""): h.update(ch)
    return h.hexdigest()

README_TXT = """========================================================================
  CY63300 / SEHTAG 论文全表 Vivado 复测服务器任务包（P1.5N SERVER R1）
========================================================================

【一分钟上手】
1. 请将本压缩包解压到磁盘空间充足（建议 >= 20 GB）的英文短路径，
   例如 Windows: D:\\CY_SIM\\P15N_RUN  或 Linux: /data/p15n_run
   （严禁解压到含中文/空格路径，严禁占用 C 盘）。
2. 环境需求：
   - Vivado 2022.2（需 xvlog / xelab / xsim 在 PATH 中，或设置环境变量 VIVADO_BIN）
   - Python 3.8+（标准库即可，无需第三方 pip 包）
   - 无需 CY63300 实物芯片，无需开发板，无需联网；全部 RV32IM 固件已预编译并校验。
3. 一键运行（Windows 双击 .cmd，Linux 执行 bash *.sh）：
   - 01_START.cmd / 01_START.sh   : 【默认正式入口】自动环境检查 → 快速冒烟 → 通过后自动进入正式全量并发仿真 → 自动打包 RETURN ZIP。
   - 02_SMOKE.cmd / 02_SMOKE.sh   : 【仅短测自检】写入独立 work/smoke/，用于首次验证环境，不混入正式结果。
   - 03_RECOVER.cmd / 03_RECOVER.sh : 【断点续跑】意外中断/重启后运行，自动跳过已完成 PASS 项，续跑剩余项并打包 RETURN ZIP。
   - 04_COLLECT.cmd / 04_COLLECT.sh : 【仅打包回传】不重跑仿真，直接把当前 work/formal/ 进度打包为 RETURN ZIP。
   - 05_STATUS.cmd / 05_STATUS.sh   : 【查看进度】实时查看各队列 PASS / FAIL / INCOMPLETE 数量。
4. 结果回传：
   - 运行结束后，只需将 RETURN/ 目录下最新生成的：
     RETURN_P15N_R1_FULL_<状态>_<日期时间>.zip
     原样发回负责人即可（部分完成或失败也请把对应 ZIP 发回，不要只发截图）。

【队列与耗时提醒】
- 队列 A（表 VII 正常 BASE/SEHTAG 10 万次中断）：单场景约 10^10 周期，耗时最长，建议高主频 CPU 多核并发。
- 队列 B（表 VIII 全部 18 项 MiBench / 14 份原样镜像）：总计约 15 亿周期，服务器约数小时内完成。
- 队列 C（表 IV 十行 + 表 X 正常队列 + 表 XII 20 格）与队列 D（表 XIV 33 格 + 表 IX 静态统计）：较快完成。
- 可通过编辑 config/server.json 中的 max_workers 调整最大并发数（默认 4，程序会自动按 CPU/内存限流）。
- 100 MHz FPGA 综合与布局布线（表 V/VI/XI/XIII）默认关闭（enable_hw_synth=false），待确认后另行启动。

详细说明请查阅 docs/ 目录（含《零基础手动Vivado仿真.md》与《常见报错与解决方法.md》）。
"""

def write_cmd(name: str, mode: str):
    content = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal\r\n"
        "set \"PY=python\"\r\n"
        "where python >nul 2>nul || if exist \"D:\\python\\python.exe\" set \"PY=D:\\python\\python.exe\"\r\n"
        f"\"%PY%\" -B \"%~dp0engine\\common\\runner.py\" --mode {mode} %*\r\n"
        "set \"RC=%ERRORLEVEL%\"\r\n"
        "echo.\r\n"
        "echo [EXIT CODE: %RC%]\r\n"
        "exit /b %RC%\r\n"
    )
    (PKG / f"{name}.cmd").write_bytes(content.encode("utf-8"))

def write_sh(name: str, mode: str):
    content = (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "SCRIPT_DIR=\"$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\"\n"
        "PY=\"$(command -v python3 || command -v python)\"\n"
        f"exec \"$PY\" -B \"$SCRIPT_DIR/engine/common/runner.py\" --mode {mode} \"$@\"\n"
    )
    (PKG / f"{name}.sh").write_bytes(content.encode("utf-8"))

def main():
    (PKG / "00_先读我.txt").write_text(README_TXT, encoding="utf-8")
    for name, mode in [
        ("01_START", "start"), ("02_SMOKE", "smoke"),
        ("03_RECOVER", "recover"), ("04_COLLECT", "collect"), ("05_STATUS", "status")
    ]:
        write_cmd(name, mode)
        write_sh(name, mode)

    tasks_cfg = json.loads((PKG / "config/tasks.json").read_text(encoding="utf-8"))
    skipped = json.loads((PKG / "manifests/skipped_items.json").read_text(encoding="utf-8"))

    # 8 docs/*.md files
    docs = {
        "实验任务书.md": f"""# CY63300 / SEHTAG P1.5N 服务器全表复测任务书

- **版本**：`P1.5N_SERVER_R1`（2026-12-23）
- **统一 RTL 架构**：`M3_HAT_G0_COMMIT` + 2 行标准 RISC-V `clint.v`/`tinyriscv.v` 中断修复（零位图、16 路分组分配、32 路释放匹配、完整 4 拍桥接、HAT=256、MC=8、Q=8、recent-free=4）。
- **配对 BASE 架构**：`BASE_DIRECT`（侵入式直接指针空闲链表，保留空池/越界/对齐检查与 LIFO 顺序）。
- **可执行任务总数**：`{tasks_cfg['total_tasks']}` 项（分 A/B/C/D 四队列并行，1 轮完整规模；保留 `formal_rounds` 参数以支持后续多轮）。
- **核心原则**：严禁位图、严禁人为等待、严禁伪造输出；功能正确性（`func_pass`）与性能偏差（`±5%` 未舍入双向判定）严格分列。
""",
        "实验环境配置.md": """# 实验环境配置说明（Windows / Linux 通用）

## 必需环境
1. **Xilinx Vivado 2022.2**（至少包含命令行仿真器 `xvlog`、`xelab`、`xsim`）：
   - Windows：将 `D:\\Xilinx\\Vivado\\2022.2\\bin` 加入 `PATH`，或设置环境变量 `VIVADO_BIN`。
   - Linux：执行 `source /opt/Xilinx/Vivado/2022.2/settings64.sh`，或设置 `VIVADO_BIN`。
2. **Python 3.8+**（仅依赖标准库，无需安装任何 pip 包）。
3. **磁盘与内存**：建议工作盘剩余空间 `>= 20 GB`、可用内存 `>= 8 GB`（脚本自动按 CPU 核心数与可用内存动态限制并发数）。

## 可选环境
- **RISC-V GCC (`riscv-none-embed-gcc` / `riscv32-unknown-elf-gcc`)**：全部测试固件（ELF/BIN/HEX）已预编译并经 SHA-256 冻结；仅在需要运行 Table IX 离线 `objdump`/`size` 静态统计或自行重编固件时需要。
""",
        "零基础手动Vivado仿真.md": """# 零基础手动 Vivado XSim 仿真教程

本教程演示如何在不依赖自动化脚本的情况下，于解压根目录手动执行一条完整的 Vivado XSim 仿真（以 **Table VIII CRC32 / FW01** 为例）。

## 1. Windows PowerShell 手动执行
```powershell
cd D:\\CY_SIM\\P15N_RUN
mkdir manual_run; cd manual_run
xvlog -i ../engine/rtl -d BASE_MODE ../engine/table08/tb_bench.v ../engine/rtl/bnbcache.v ../engine/rtl/clint.v ../engine/rtl/combined.v ../engine/rtl/csr_reg.v ../engine/rtl/ctrl.v ../engine/rtl/div.v ../engine/rtl/ex.v ../engine/rtl/fnld.v ../engine/rtl/fnst.v ../engine/rtl/gen_dff.v ../engine/rtl/hat_core_param.v ../engine/rtl/id.v ../engine/rtl/id_ex.v ../engine/rtl/if_id.v ../engine/rtl/ldptr.v ../engine/rtl/mcu_memory_security.v ../engine/rtl/mcu_security_system.v ../engine/rtl/memory_security_instruction_handler.v ../engine/rtl/metacache_t4.v ../engine/rtl/pc_reg.v ../engine/rtl/ram.v ../engine/rtl/regs.v ../engine/rtl/rib.v ../engine/rtl/seu.v ../engine/rtl/tcu.v ../engine/rtl/tinyriscv.v
xelab d3 -relax -debug typical -s MANUAL_SIM
xsim MANUAL_SIM -testplusarg ROM=../engine/table08/images/FW01.hex -testplusarg PARK=3f4 -testplusarg BOOT=0 -runall
```

## 2. Linux Bash 手动执行
```bash
cd /data/p15n_run && mkdir -p manual_run && cd manual_run
xvlog -i ../engine/rtl -d BASE_MODE ../engine/table08/tb_bench.v ../engine/rtl/*.v
xelab d3 -relax -debug typical -s MANUAL_SIM
xsim MANUAL_SIM -testplusarg ROM=../engine/table08/images/FW01.hex -testplusarg PARK=3f4 -testplusarg BOOT=0 -runall
```
> 注意：Linux 通配符若包含 `defines.v`，请排除 `defines.v`（它由 `-i ../engine/rtl` 通过 `` `include `` 引入）。看到 `BENCH_END` 与 `M0=43524333` 即证明仿真成功。
""",
        "计量方法.md": """# 统一计量方法与误差判定规则

1. **Table IV**：`Cycles/op = (C_test - C_empty) / N`（`N >= 100,000`），`Extra = SEHTAG - BASE`，`Sec. stalls = Δsec_stall / N`（同时记录硬件 `first_hit_ex` 与 `CSR 0x7C3` 代理，不混列）。
2. **Table VII（正常组）**：硬件定时器每 100,000 拍触发中断并锁存 `irq_stamp = cycle[31:0]`，ISR 首句 `csrr 0xc00` 读取 `Tread`，报告 `Tread - T0` 的 P99（第 `ceil(0.99*N)` 项）与 Max，同步核验 `lost=dup=timeout=deadline_miss=faults=0`。
3. **Table VIII（18 项 MiBench）**：`cyc/unit = 有效窗口总周期 / 单位数`，`16 MHz 折算吞吐 = 16,000,000 / (cyc/unit)`（`qsort` 为 `cyc/run / 16,000,000` 秒）；严禁通过改频率修改周期数。
4. **Table X（正常队列）**：按 `EPISODES` 独立复位批次采集每阶段软件 `Δmcycle/op` 的均值、P99 与 Max，并核验 `r0 == old_a0` 与重用后载荷读写。
5. **Table XII**：按申请前 `live + Q + free == CAP` 守恒记录精确 `Q=0` 预填首笔延迟与固定 64 对象查询延迟。
6. **Table XIV**：`MC=4/8/16 × WS=1/4/8/16/32/64`（`WS=1` 跳过热点场景 b），逐事件核对 `hit/victim/evict/age`。
7. **±5% 双向判定**：按未舍入相对偏差 `100 * (measured - paper) / paper`，绝对值 `<= 5.0%` 视为进入目标范围；功能通过与性能达标严格分列。
""",
        "任务清单.md": "\n".join(
            ["# 可执行任务清单（config/tasks.json）", "", "| 序号 | 任务 ID | 表号 | 队列 | 模式 | 冒烟包含 |", "|---:|---|---|---|---|---|"] +
            [f"| {i+1} | `{t['id']}` | {t['table']} | {t['queue']} | `{t['mode']}` | {'是' if t.get('smoke') else '否'} |"
             for i, t in enumerate(tasks_cfg["tasks"])]
        ) + "\n",
        "跳过项目与原因.md": "\n".join(
            ["# 本轮跳过项目与原因清单（manifests/skipped_items.json）", "", "| 编号 | 对应表/图 | 跳过原因 |", "|---|---|---|"] +
            [f"| `{s['id']}` | {s['table']} | {s['reason']} |" for s in skipped["items"]]
        ) + "\n",
        "常见报错与解决方法.md": """# 常见报错与解决方法

1. **`Vivado xvlog/xelab/xsim not detected`**：请设置环境变量 `VIVADO_BIN` 指向 `Vivado/2022.2/bin`，或执行 Linux `settings64.sh`。
2. **`Package SHA256SUMS integrity check failed`**：解压不完整或误改了包内文件，请重新完整解压原 ZIP。
3. **`Low disk < 2.0GB`**：工作盘空间不足，程序已自动暂停派发新任务（不会删除历史日志），清理磁盘后执行 `03_RECOVER` 续跑即可。
4. **进程意外关闭/断电**：确认残留 `xsimk` 进程已退出后，直接运行 `03_RECOVER.cmd` / `bash 03_RECOVER.sh`，已完成 PASS 项将自动跳过。
5. **Table IX `RISC-V objdump/size not found`**：不影响其余 85 项 Vivado 仿真，如需跑 Table IX 静态统计请将 RISC-V 工具链加入 PATH。
""",
        "结果回传说明.md": """# 结果回传说明

- 运行结束后，打开包根目录下的 `RETURN/` 文件夹，找到最新生成的：
  `RETURN_P15N_R1_FULL_<DONE|INCOMPLETE|FAILED>_<YYYYMMDD_HHMMSS>.zip`
- 只需将该 ZIP 原样发回任务负责人即可，无需手动挑选日志或截图。
- 如中途需先回传当前进度，运行 `04_COLLECT.cmd` / `bash 04_COLLECT.sh` 即可立即生成当前快照 ZIP。
"""
    }
    for fname, txt in docs.items():
        (PKG / "docs" / fname).write_text(txt, encoding="utf-8")

    # Generate SHA256SUMS.txt covering all files in PKG (except SHA256SUMS.txt itself)
    sha_lines = []
    for p in sorted(PKG.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            sha_lines.append(f"{sha256_file(p)}  {p.relative_to(PKG).as_posix()}")
    (PKG / "SHA256SUMS.txt").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    # Package CY63300_P15N_SERVER_R1.zip (single English root)
    if ZPATH.exists():
        ZPATH.unlink()
    with zipfile.ZipFile(ZPATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(PKG.rglob("*")):
            if p.is_file():
                zf.write(p, f"CY63300_P15N_SERVER_R1/{p.relative_to(PKG).as_posix()}")
    print(f"Stage 3 complete: {ZPATH} ({ZPATH.stat().st_size / (1024*1024):.2f} MB, {len(sha_lines)+1} files)")

if __name__ == "__main__":
    main()
