#!/usr/bin/env python3
"""Phase 1: Create 16 Table IV archive folders + build/, verify toolchain & Repo_Fanglongrui
cleanliness, verify Table X full-CPU & Table XII SHA-256 archives, and run untouched V0 tinyriscv
baseline to confirm hat_enable=0 and measure raw BASE loop / LW / SW cycles.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_iv_instruction_latency")
REPO = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui")
RTL_CORE = REPO / "rtl" / "core"
RTL_PERIPHS = REPO / "rtl" / "perips"
TX_FULL = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableX_隔离队列与内存重用复现\整核HAT接入复测_20261213")
TXII_OBS = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableXII_HAT容量与分配延迟复现")

IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")
RV_GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")

FOLDERS = [
    "01_论文原文与实验要求",
    "02_历史实验复核",
    "03_原始RTL基线",
    "04_BASE实验",
    "05_SEHTAG实验",
    "06_完整CPU集成",
    "07_内存分配与释放",
    "08_MetaCache与LDMeta",
    "09_受检访存与异常检测",
    "10_空循环及安全停顿统计",
    "11_单变量对照实验",
    "12_数学一致性与误差分析",
    "13_独立复核",
    "14_论文对照图表",
    "15_最终实验报告",
    "16_一键复测脚本与说明",
    "build",
]


def run_cmd(cmd, timeout=90, cwd=None):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + str(GCC_BIN) + os.pathsep + e.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e, cwd=cwd)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def verify_sha256_txt(sha_file: Path, base_dir: Path):
    ok, total, bad = 0, 0, []
    for line in sha_file.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or "  " not in s and " *" not in s:
            parts = s.split(None, 1)
            if len(parts) != 2:
                continue
            exp, rel = parts[0].strip(), parts[1].strip().lstrip("*")
        else:
            parts = s.split(None, 1)
            exp, rel = parts[0].strip(), parts[1].strip().lstrip("*")
        total += 1
        fp = base_dir / rel
        if fp.exists() and sha256_file(fp).lower() == exp.lower():
            ok += 1
        else:
            bad.append(rel)
    return ok, total, bad


def main():
    for f in FOLDERS:
        (ROOT / f).mkdir(parents=True, exist_ok=True)

    # 1. Toolchain & Read-only repo check
    git_st = run_cmd(["git", "-C", str(REPO), "status", "--porcelain"]).stdout.strip()
    git_head = run_cmd(["git", "-C", str(REPO), "rev-parse", "HEAD"]).stdout.strip()
    assert git_st == "", f"Original repo must be clean: {git_st}"
    iv_ver = run_cmd([IVERILOG, "-V"]).stdout.splitlines()[:4]
    gcc_ver = run_cmd([RV_GCC, "--version"]).stdout.splitlines()[:2]

    # 2. Verify historical Table X full-CPU SHA256.txt & Table XII SHA256校验清单.json
    tx_ok, tx_tot, tx_bad = verify_sha256_txt(TX_FULL / "SHA256.txt", TX_FULL)
    txii_m = json.loads((TXII_OBS / "SHA256校验清单.json").read_text(encoding="utf-8"))
    txii_files = txii_m.get("files", txii_m)
    txii_ok = sum(1 for rel, info in txii_files.items()
                  if (TXII_OBS / rel).exists() and sha256_file(TXII_OBS / rel) == (info["sha256"] if isinstance(info, dict) else info))

    # 3. Verify Table X full-CPU baseline regression in isolated build/ (never touches TX_FULL!)
    tx_rtl_files = sorted((TX_FULL / "A" / "rtl").glob("*.v"))
    vvp_tx = ROOT / "build" / "tx_fullcpu_reg.vvp"
    c_tx = run_cmd([
        IVERILOG, "-g2012", "-I", str(TX_FULL / "A" / "rtl"), "-s", "tb",
        "-o", str(vvp_tx),
    ] + [str(p) for p in tx_rtl_files] + [str(TX_FULL / "tb.sv")])
    assert c_tx.returncode == 0, f"TX full-CPU regression compile failed: {c_tx.stderr}"

    # Copy TX write rom.hex to build/ and run 1 round
    rom_src = TX_FULL / "A" / "wrapper" / "write" / "rom.hex"
    rom_lines = [l.strip() for l in rom_src.read_text(encoding="utf-8").splitlines() if l.strip()]
    (ROOT / "build" / "rom.hex").write_text("\n".join(rom_lines) + "\n", encoding="utf-8")
    s_tx = run_cmd([VVP, str(vvp_tx), f"+N={len(rom_lines)}", "+R=1"], cwd=str(ROOT / "build"))
    assert s_tx.returncode == 0, f"TX full-CPU regression sim failed: {s_tx.stderr}"
    (ROOT / "02_历史实验复核" / "tx_fullcpu_baseline_rerun.log").write_text(s_tx.stdout + "\n" + s_tx.stderr, encoding="utf-8")
    tx_halt = [l for l in s_tx.stdout.splitlines() if l.startswith("HALT,")]
    tx_end = [l for l in s_tx.stdout.splitlines() if l.startswith("END,")]

    # 4. Run untouched Repo_Fanglongrui tinyriscv.v baseline (verify hat_enable==0 & measure raw loop/LW/SW)
    tb_orig = ROOT / "03_原始RTL基线" / "tb_v0_orig_tinyriscv.v"
    tb_orig.write_text(r'''`timescale 1ns/1ps
`include "defines.v"
module tb_v0_orig_tinyriscv;
    reg clk = 0, rst = 0;
    always #5 clk = ~clk;
    wire [31:0] pc, addr, wd, rd;
    wire req, we, tagwe;
    wire [3:0] tag, tagout;
    reg [31:0] rom [0:255];
    wire [31:0] instr = rom[pc[9:2]];

    ram u_ram(.clk(clk), .rst(rst), .we_i(req && we), .addr_i(addr - 32'h20000000),
              .data_i(wd), .data_o(rd), .tag_we_i(1'b0), .tag_i(4'h0), .tag_o(tagout));

    tinyriscv dut(
        .clk(clk), .rst(rst),
        .rib_pc_addr_o(pc), .rib_pc_data_i(instr),
        .rib_ex_data_i(rd), .rib_ex_tag_i(tagout),
        .rib_ex_tag_we_o(tagwe), .rib_ex_tag_o(tag),
        .rib_ex_addr_o(addr), .rib_ex_req_o(req), .rib_ex_we_o(we), .rib_ex_data_o(wd),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0),
        .rib_hold_flag_i(1'b0), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
    );

    integer cyc, i, t0, t1, t2, t3;
    initial begin
        for (i = 0; i < 256; i = i + 1) rom[i] = 32'h00000013; /* NOP */
        /* Tiny hand-assembled RV32I benchmark verifying untouched V0 tinyriscv:
         * 0x00: lui  x10, 0x20000        -> x10 = 0x20000000
         * 0x04: addi x11, x0, 100        -> loop count N=100
         * 0x08: addi x12, x0, 0x123
         * 0x0c: sw   x12, 0(x10)
         * 0x10: csrr x20, cycle (0xC00)  -> t0 (empty loop start)
         * 0x14: addi x11, x11, -1        -> empty loop body
         * 0x18: bne  x11, x0, -4 (0x14)
         * 0x1c: csrr x21, cycle (0xC00)  -> t1 (empty loop end)
         * 0x20: addi x11, x0, 100        -> N=100 LW loop
         * 0x24: csrr x22, cycle (0xC00)  -> t2 (LW loop start)
         * 0x28: lw   x13, 0(x10)
         * 0x2c: addi x11, x11, -1
         * 0x30: bne  x11, x0, -8 (0x28)
         * 0x34: csrr x23, cycle (0xC00)  -> t3 (LW loop end)
         * 0x38: addi x11, x0, 100        -> N=100 SW loop
         * 0x3c: csrr x24, cycle (0xC00)  -> t4 (SW loop start)
         * 0x40: sw   x12, 0(x10)
         * 0x44: addi x11, x11, -1
         * 0x48: bne  x11, x0, -8 (0x40)
         * 0x4c: csrr x25, cycle (0xC00)  -> t5 (SW loop end)
         * 0x50: addi x31, x0, 1          -> DONE sentinel
         * 0x54: jal  x0, 0               -> park
         */
        rom[0]  = 32'h20000537; /* lui x10, 0x20000 */
        rom[1]  = 32'h06400593; /* addi x11, x0, 100 */
        rom[2]  = 32'h12300613; /* addi x12, x0, 0x123 */
        rom[3]  = 32'h00c52023; /* sw x12, 0(x10) */
        rom[4]  = 32'hc0002a73; /* csrr x20, cycle */
        rom[5]  = 32'hfff58593; /* addi x11, x11, -1 */
        rom[6]  = 32'hfe059ee3; /* bne x11, x0, -4 */
        rom[7]  = 32'hc0002af3; /* csrr x21, cycle */
        rom[8]  = 32'h06400593; /* addi x11, x0, 100 */
        rom[9]  = 32'hc0002b73; /* csrr x22, cycle */
        rom[10] = 32'h00052683; /* lw x13, 0(x10) */
        rom[11] = 32'hfff58593; /* addi x11, x11, -1 */
        rom[12] = 32'hfe059ce3; /* bne x11, x0, -8 */
        rom[13] = 32'hc0002bf3; /* csrr x23, cycle */
        rom[14] = 32'h06400593; /* addi x11, x0, 100 */
        rom[15] = 32'hc0002c73; /* csrr x24, cycle */
        rom[16] = 32'h00c52023; /* sw x12, 0(x10) */
        rom[17] = 32'hfff58593; /* addi x11, x11, -1 */
        rom[18] = 32'hfe059ce3; /* bne x11, x0, -8 */
        rom[19] = 32'hc0002cf3; /* csrr x25, cycle */
        rom[20] = 32'h00100f93; /* addi x31, x0, 1 */
        rom[21] = 32'h0000006f; /* jal x0, 0 */

        rst = 0; repeat(4) @(negedge clk); rst = 1;
        for (cyc = 0; cyc < 3000; cyc = cyc + 1) begin
            @(posedge clk);
            if (dut.u_regs.regs[31] == 32'd1) begin
                $display("V0_ORIG_CPU,hat_enable=%b,x13=0x%x,empty100=%0d,lw100=%0d,sw100=%0d,lw_net=%.3f,sw_net=%.3f",
                    dut.hat_enable, dut.u_regs.regs[13],
                    dut.u_regs.regs[21] - dut.u_regs.regs[20],
                    dut.u_regs.regs[23] - dut.u_regs.regs[22],
                    dut.u_regs.regs[25] - dut.u_regs.regs[24],
                    ((dut.u_regs.regs[23] - dut.u_regs.regs[22]) - (dut.u_regs.regs[21] - dut.u_regs.regs[20])) / 100.0,
                    ((dut.u_regs.regs[25] - dut.u_regs.regs[24]) - (dut.u_regs.regs[21] - dut.u_regs.regs[20])) / 100.0);
                $finish;
            end
        end
        $display("V0_ORIG_CPU_TIMEOUT");
        $finish;
    end
endmodule
''', encoding="utf-8")

    # Gather untouched Repo_Fanglongrui RTL files needed for tinyriscv + ram
    v0_srcs = [
        RTL_CORE / "clint.v", RTL_CORE / "csr_reg.v", RTL_CORE / "ctrl.v", RTL_CORE / "div.v",
        RTL_CORE / "ex.v", RTL_CORE / "id.v", RTL_CORE / "id_ex.v", RTL_CORE / "if_id.v",
        RTL_CORE / "pc_reg.v", RTL_CORE / "regs.v", RTL_CORE / "bnbcache.v", RTL_CORE / "tcu.v",
        RTL_CORE / "seu.v", RTL_CORE / "ldptr.v", RTL_CORE / "fnst.v", RTL_CORE / "fnld.v",
        RTL_CORE / "mcu_memory_security.v", RTL_CORE / "tinyriscv.v",
        REPO / "rtl" / "utils" / "gen_dff.v",
        RTL_PERIPHS / "ram.v",
        tb_orig,
    ]
    vvp_v0 = ROOT / "build" / "v0_orig_cpu.vvp"
    c_v0 = run_cmd([IVERILOG, "-g2012", "-I", str(RTL_CORE), "-o", str(vvp_v0)] + [str(p) for p in v0_srcs])
    assert c_v0.returncode == 0, f"V0 orig CPU compile failed: {c_v0.stderr}"
    s_v0 = run_cmd([VVP, str(vvp_v0)])
    assert s_v0.returncode == 0, f"V0 orig CPU sim failed: {s_v0.stderr}"
    (ROOT / "03_原始RTL基线" / "v0_orig_tinyriscv.log").write_text(s_v0.stdout + "\n" + s_v0.stderr, encoding="utf-8")
    v0_line = [l for l in s_v0.stdout.splitlines() if l.startswith("V0_ORIG_CPU")][0]

    info = {
        "python": sys.version,
        "iverilog": iv_ver,
        "gcc": gcc_ver,
        "repo_head": git_head,
        "repo_git_status_porcelain": git_st,
        "tx_fullcpu_sha256_verified": f"{tx_ok}/{tx_tot}",
        "tx_fullcpu_sha256_bad": tx_bad,
        "txii_sha256_verified": f"{txii_ok}/{len(txii_files)}",
        "tx_fullcpu_baseline_halt": tx_halt,
        "tx_fullcpu_baseline_end_ops": len(tx_end),
        "v0_orig_tinyriscv_baseline": v0_line,
    }
    (ROOT / "01_论文原文与实验要求" / "phase1_env_and_audit.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
