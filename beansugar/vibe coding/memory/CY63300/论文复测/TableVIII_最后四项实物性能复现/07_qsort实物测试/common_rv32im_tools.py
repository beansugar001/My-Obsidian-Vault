"""Shared offline build, static RevC gate, full RV32IM C-ISS, and Dual-RTL (tinyriscv_std + fanglongrui_tag) verification toolkit."""

import hashlib
import json
import os
import pathlib
import re
import struct
import subprocess as sp
import sys

os.environ["PATH"] = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin;" + os.environ.get("PATH", "")

WORK = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_batch3")
OBS = pathlib.Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableVIII_第三批_Blowfish_Stringsearch_ADPCM实物复现")
PREFIX = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-"
HOST_GCC = "gcc"
RTL_STD = pathlib.Path(r"D:\project\tools\tinyriscv-master\rtl")
RTL_TAG = pathlib.Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl")

SUBWORD_OPS = {"sb", "sh", "lb", "lh", "lbu", "lhu"}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def run_cmd(cmd, cwd=None, timeout=300):
    r = sp.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"CMD FAILED ({r.returncode}): {cmd}\nSTDOUT:\n{r.stdout[-2000:]}\nSTDERR:\n{r.stderr[-2000:]}")
    return r.stdout + ("\n" + r.stderr if r.stderr else "")


def write_hex_words(bin_bytes: bytes, hex_path: pathlib.Path, total_words: int):
    assert len(bin_bytes) % 4 == 0
    words = list(struct.unpack(f"<{len(bin_bytes)//4}I", bin_bytes))
    assert len(words) <= total_words
    words.extend([0xFFFFFFFF] * (total_words - len(words)))
    hex_path.write_text("\n".join(f"{w:08x}" for w in words) + "\n", encoding="utf-8")


def static_audit_revc(bin_path: pathlib.Path, dis_path: pathlib.Path, target_size: int, allow_subword: bool = False):
    data = bin_path.read_bytes()
    words = struct.unpack(f"<{len(data)//4}I", data)
    dis_txt = dis_path.read_text(encoding="utf-8", errors="replace")

    subword_hits = []
    tp_hits = []
    mcycle_hits = []
    inst_count = 0
    for ln in dis_txt.splitlines():
        m = re.match(r"^\s*([0-9a-f]+):\s+([0-9a-f]{8})\s+(\S+)(?:\s+(.*))?$", ln)
        if not m:
            continue
        addr = int(m.group(1), 16)
        mnem = m.group(3)
        ops = m.group(4) or ""
        if addr < target_size:
            inst_count += 1
        if mnem in SUBWORD_OPS:
            subword_hits.append(ln.strip())
        if re.search(r"\btp\b", ops):
            tp_hits.append(ln.strip())
        if "mcycle" in ops.lower() or "0xb00" in ops.lower():
            mcycle_hits.append(ln.strip())

    ff_words = [i * 4 for i, w in enumerate(words) if w == 0xFFFFFFFF]
    tail_off = (target_size - 16) // 4
    tail_words = [f"0x{w:08X}" for w in words[tail_off:tail_off + 4]]
    # Tail layout: [target_size-16]=jal ra,+4 (0x004000EF), [target_size-12..target_size-4]=0x0000006F x3
    tail_ok = (words[tail_off] == 0x004000EF and all(w == 0x0000006F for w in words[tail_off + 1:tail_off + 4]))
    first_word_ok = (words[0] == 0x00000497)  # auipc s1, 0

    audit = {
        "size_bytes": len(data),
        "target_size": target_size,
        "size_ok": len(data) == target_size,
        "sha256": sha256_bytes(data),
        "first_word": f"0x{words[0]:08X}",
        "first_word_ok": first_word_ok,
        "tail_words": tail_words,
        "tail_ok": tail_ok,
        "subword_count": len(subword_hits),
        "subword_ok": True if allow_subword else (len(subword_hits) == 0),
        "tp_count": len(tp_hits),
        "mcycle_count": len(mcycle_hits),
        "ff_word_count": len(ff_words),
        "static_dis_words": inst_count,
    }
    audit["all_ok"] = bool(
        audit["size_ok"] and audit["first_word_ok"] and audit["tail_ok"]
        and audit["subword_ok"] and audit["tp_count"] == 0
        and audit["mcycle_count"] == 0 and audit["ff_word_count"] == 0
    )
    return audit


# Full RV32IM C ISS supporting 64 KiB ROM, 64 KiB SRAM (0x20000000..0x2000FFFF),
# MMIO stub for SYSCTRL (0x40021800..) & GPIO (0x40000200..), and cycle CSR (0xC00/0xC80)
ISS_RV32IM_C = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint32_t U;
typedef int32_t  S;

static U rom[16384];   /* up to 64 KiB */
static U ram[16384];   /* 64 KiB: 0x20000000..0x2000FFFF */
static U r[32];
static U gpio_regs[64];
static U sysctrl_regs[16];
static U gpio_toggles = 0;
static U gpio_last_odr = 0;

static inline U load32(U base, U rom_sz, U addr, int *err) {
    if (addr & 3u) { *err = 101; return 0; }
    if (addr >= base && addr - base < rom_sz) return rom[(addr - base) >> 2];
    if (addr >= 0x20000000u && addr < 0x20010000u) return ram[(addr - 0x20000000u) >> 2];
    if (addr >= 0x40000200u && addr < 0x40000300u) return gpio_regs[(addr - 0x40000200u) >> 2];
    if (addr >= 0x40021800u && addr < 0x40021840u) return sysctrl_regs[(addr - 0x40021800u) >> 2];
    *err = 102;
    return 0;
}

static inline void store32(U addr, U val, int *err) {
    if (addr & 3u) { *err = 103; return; }
    if (addr >= 0x20000000u && addr < 0x20010000u) {
        ram[(addr - 0x20000000u) >> 2] = val;
        return;
    }
    if (addr >= 0x40000200u && addr < 0x40000300u) {
        U idx = (addr - 0x40000200u) >> 2;
        if (idx == 1 && (val & 1u) != (gpio_last_odr & 1u)) {
            gpio_toggles++;
        }
        if (idx == 1) gpio_last_odr = val;
        gpio_regs[idx] = val;
        return;
    }
    if (addr >= 0x40021800u && addr < 0x40021840u) {
        sysctrl_regs[(addr - 0x40021800u) >> 2] = val;
        return;
    }
    *err = 104;
}

static inline uint8_t load8(U base, U rom_sz, U addr, int *err) {
    U w = load32(base, rom_sz, addr & ~3u, err);
    return (uint8_t)((w >> ((addr & 3u) * 8u)) & 0xFFu);
}

static inline uint16_t load16(U base, U rom_sz, U addr, int *err) {
    if (addr & 1u) { *err = 105; return 0; }
    U w = load32(base, rom_sz, addr & ~3u, err);
    return (uint16_t)((w >> ((addr & 2u) * 8u)) & 0xFFFFu);
}

static inline void store8(U addr, uint8_t v, int *err) {
    U a = addr & ~3u;
    if (a < 0x20000000u || a >= 0x20010000u) { *err = 106; return; }
    U sh = (addr & 3u) * 8u;
    U w = ram[(a - 0x20000000u) >> 2];
    w = (w & ~(0xFFu << sh)) | ((U)v << sh);
    ram[(a - 0x20000000u) >> 2] = w;
}

static inline void store16(U addr, uint16_t v, int *err) {
    if (addr & 1u) { *err = 107; return; }
    U a = addr & ~3u;
    if (a < 0x20000000u || a >= 0x20010000u) { *err = 108; return; }
    U sh = (addr & 2u) * 8u;
    U w = ram[(a - 0x20000000u) >> 2];
    w = (w & ~(0xFFFFu << sh)) | ((U)v << sh);
    ram[(a - 0x20000000u) >> 2] = w;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "usage: iss bin base park_off [dump_addr dump_len dump_out] [init_addr init_bin]\n");
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { fprintf(stderr, "open fail %s\n", argv[1]); return 3; }
    size_t n = fread(rom, 1, sizeof(rom), f);
    fclose(f);
    U rom_sz = (U)n;
    U base = (U)strtoul(argv[2], NULL, 0);
    U park_off = (U)strtoul(argv[3], NULL, 0);

    if (argc >= 9) {
        U init_addr = (U)strtoul(argv[7], NULL, 0);
        FILE *fi = fopen(argv[8], "rb");
        if (!fi) { fprintf(stderr, "open init fail\n"); return 4; }
        size_t ni = fread((uint8_t *)ram + (init_addr - 0x20000000u), 1, 0x10000u - (init_addr - 0x20000000u), fi);
        fclose(fi);
        (void)ni;
    }

    U pc = base;
    U park_pc = base + park_off;
    uint64_t insts = 0;
    uint64_t mem_loads = 0, mem_stores = 0;
    int err = 0;
    r[1] = 0x4C80688Au;

    while (insts < 1500000000ULL) {
        if (pc == park_pc) break;
        if (pc < base || pc - base >= rom_sz || (pc & 3u)) { err = 1; break; }
        U x = rom[(pc - base) >> 2];
        if (x == 0xFFFFFFFFu) { err = 2; break; }
        U op = x & 0x7Fu;
        U d  = (x >> 7) & 31u;
        U f3 = (x >> 12) & 7u;
        U rs1 = (x >> 15) & 31u;
        U rs2 = (x >> 20) & 31u;
        U f7 = (x >> 25) & 0x7Fu;
        U a = r[rs1], b = r[rs2];
        S imm_i = (S)x >> 20;
        U next_pc = pc + 4u;
        insts++;

        switch (op) {
        case 0x37: r[d] = x & 0xFFFFF000u; break; /* LUI */
        case 0x17: r[d] = pc + (x & 0xFFFFF000u); break; /* AUIPC */
        case 0x6F: { /* JAL */
            S imm = ((x & 0x80000000u) ? (S)0xFFF00000u : 0)
                  | (S)(x & 0x000FF000u)
                  | (S)((x & 0x00100000u) >> 9)
                  | (S)((x & 0x7FE00000u) >> 20);
            r[d] = next_pc;
            next_pc = pc + (U)imm;
            break;
        }
        case 0x67: /* JALR */
            r[d] = next_pc;
            next_pc = (a + (U)imm_i) & ~1u;
            break;
        case 0x63: { /* BRANCH */
            S imm = ((x & 0x80000000u) ? (S)0xFFFFF000u : 0)
                  | (S)((x & 0x80u) << 4)
                  | (S)((x >> 20) & 0x7E0u)
                  | (S)((x >> 7) & 0x1Eu);
            int take = 0;
            if (f3 == 0) take = (a == b);
            else if (f3 == 1) take = (a != b);
            else if (f3 == 4) take = ((S)a < (S)b);
            else if (f3 == 5) take = ((S)a >= (S)b);
            else if (f3 == 6) take = (a < b);
            else if (f3 == 7) take = (a >= b);
            else err = 3;
            if (take) next_pc = pc + (U)imm;
            break;
        }
        case 0x03: { /* LOAD */
            U addr = a + (U)imm_i;
            mem_loads++;
            if (f3 == 0) r[d] = (U)(S)(int8_t)load8(base, rom_sz, addr, &err);
            else if (f3 == 1) r[d] = (U)(S)(int16_t)load16(base, rom_sz, addr, &err);
            else if (f3 == 2) r[d] = load32(base, rom_sz, addr, &err);
            else if (f3 == 4) r[d] = (U)load8(base, rom_sz, addr, &err);
            else if (f3 == 5) r[d] = (U)load16(base, rom_sz, addr, &err);
            else err = 4;
            break;
        }
        case 0x23: { /* STORE */
            S imm = ((S)(x & 0xFE000000u) >> 20) | (S)((x >> 7) & 31u);
            U addr = a + (U)imm;
            mem_stores++;
            if (f3 == 0) store8(addr, (uint8_t)b, &err);
            else if (f3 == 1) store16(addr, (uint16_t)b, &err);
            else if (f3 == 2) store32(addr, b, &err);
            else err = 5;
            break;
        }
        case 0x13: { /* OP-IMM */
            U sh = (x >> 20) & 31u;
            if (f3 == 0) r[d] = a + (U)imm_i;
            else if (f3 == 1) r[d] = a << sh;
            else if (f3 == 2) r[d] = ((S)a < imm_i) ? 1u : 0u;
            else if (f3 == 3) r[d] = (a < (U)imm_i) ? 1u : 0u;
            else if (f3 == 4) r[d] = a ^ (U)imm_i;
            else if (f3 == 5) r[d] = (f7 == 0x20) ? (U)((S)a >> sh) : (a >> sh);
            else if (f3 == 6) r[d] = a | (U)imm_i;
            else if (f3 == 7) r[d] = a & (U)imm_i;
            break;
        }
        case 0x33: { /* OP / M-ext */
            if (f7 == 1) {
                if (f3 == 0) r[d] = a * b;
                else if (f3 == 1) r[d] = (U)(((int64_t)(S)a * (int64_t)(S)b) >> 32);
                else if (f3 == 2) r[d] = (U)(((int64_t)(S)a * (uint64_t)b) >> 32);
                else if (f3 == 3) r[d] = (U)(((uint64_t)a * (uint64_t)b) >> 32);
                else if (f3 == 4) r[d] = (b == 0) ? 0xFFFFFFFFu : ((a == 0x80000000u && b == 0xFFFFFFFFu) ? a : (U)((S)a / (S)b));
                else if (f3 == 5) r[d] = (b == 0) ? 0xFFFFFFFFu : (a / b);
                else if (f3 == 6) r[d] = (b == 0) ? a : ((a == 0x80000000u && b == 0xFFFFFFFFu) ? 0u : (U)((S)a % (S)b));
                else if (f3 == 7) r[d] = (b == 0) ? a : (a % b);
            } else {
                U sh = b & 31u;
                if (f3 == 0) r[d] = (f7 == 0x20) ? (a - b) : (a + b);
                else if (f3 == 1) r[d] = a << sh;
                else if (f3 == 2) r[d] = ((S)a < (S)b) ? 1u : 0u;
                else if (f3 == 3) r[d] = (a < b) ? 1u : 0u;
                else if (f3 == 4) r[d] = a ^ b;
                else if (f3 == 5) r[d] = (f7 == 0x20) ? (U)((S)a >> sh) : (a >> sh);
                else if (f3 == 6) r[d] = a | b;
                else if (f3 == 7) r[d] = a & b;
            }
            break;
        }
        case 0x73: { /* SYSTEM / CSR */
            U csr = (x >> 20) & 0xFFFu;
            if (f3 == 2 && rs1 == 0) {
                if (csr == 0xC00 || csr == 0xC02) r[d] = (U)(insts & 0xFFFFFFFFULL);
                else if (csr == 0xC80 || csr == 0xC82) r[d] = (U)(insts >> 32);
                else err = 6;
            } else if (f3 == 0) {
                err = 7;
            } else {
                err = 8;
            }
            break;
        }
        case 0x0F: /* FENCE */
            break;
        default:
            err = 9;
            break;
        }
        r[0] = 0;
        if (err) break;
        pc = next_pc;
    }

    printf("ISS_STATUS err=%d pc=0x%08X insts=%llu loads=%llu stores=%llu gpio_toggles=%u\n",
           err, pc, (unsigned long long)insts, (unsigned long long)mem_loads, (unsigned long long)mem_stores, gpio_toggles);
    /* Print mailbox 0x2000F000 (32 words) */
    U mb_idx = (0x2000F000u - 0x20000000u) >> 2;
    for (int i = 0; i < 32; ++i) {
        printf("MB[%d]=0x%08X\n", i, ram[mb_idx + i]);
    }
    /* Also print extended buffer 0x2000F100 (32 words) */
    U ex_idx = (0x2000F100u - 0x20000000u) >> 2;
    for (int i = 0; i < 32; ++i) {
        printf("EX[%d]=0x%08X\n", i, ram[ex_idx + i]);
    }
    if (argc >= 7 && strcmp(argv[6], "-") != 0) {
        U daddr = (U)strtoul(argv[4], NULL, 0);
        U dlen  = (U)strtoul(argv[5], NULL, 0);
        FILE *fo = fopen(argv[6], "wb");
        if (fo) {
            fwrite((uint8_t *)ram + (daddr - 0x20000000u), 1, dlen, fo);
            fclose(fo);
        }
    }
    return err ? 1 : 0;
}
"""


def ensure_iss_exe() -> pathlib.Path:
    bin_dir = WORK / "tools"
    bin_dir.mkdir(parents=True, exist_ok=True)
    src = bin_dir / "iss_rv32im.c"
    exe = bin_dir / "iss_rv32im.exe"
    if not src.exists() or src.read_text(encoding="utf-8") != ISS_RV32IM_C:
        src.write_text(ISS_RV32IM_C, encoding="utf-8")
        run_cmd([HOST_GCC, "-O3", str(src), "-o", str(exe)])
    elif not exe.exists():
        run_cmd([HOST_GCC, "-O3", str(src), "-o", str(exe)])
    return exe


def run_iss(bin_path: pathlib.Path, base: int, park_off: int, dump_addr=0x20004000, dump_len=0, dump_out=None, init_addr=None, init_bin=None):
    exe = ensure_iss_exe()
    cmd = [str(exe), str(bin_path), hex(base), hex(park_off)]
    if dump_out is not None:
        cmd.extend([hex(dump_addr), str(dump_len), str(dump_out)])
    elif init_bin is not None:
        cmd.extend(["0x20004000", "0", "-"])
    if init_bin is not None:
        cmd.extend([hex(init_addr), str(init_bin)])
    out = run_cmd(cmd, timeout=180)
    m = re.search(r"ISS_STATUS err=(\d+) pc=(0x[0-9A-Fa-f]+) insts=(\d+) loads=(\d+) stores=(\d+) gpio_toggles=(\d+)", out)
    mb = {int(x.group(1)): int(x.group(2), 16) for x in re.finditer(r"MB\[(\d+)\]=(0x[0-9A-Fa-f]+)", out)}
    ex = {int(x.group(1)): int(x.group(2), 16) for x in re.finditer(r"EX\[(\d+)\]=(0x[0-9A-Fa-f]+)", out)}
    return {
        "err": int(m.group(1)),
        "pc": m.group(2),
        "insts": int(m.group(3)),
        "loads": int(m.group(4)),
        "stores": int(m.group(5)),
        "gpio_toggles": int(m.group(6)),
        "mb": mb,
        "ex": ex,
    }


TB_DUAL_RTL_V = r"""`timescale 1ns/1ps
`include "defines.v"

module tb_cy63300_batch2;
    reg clk = 0;
    reg rst = 0;
    always #10 clk = ~clk;

    wire [31:0] m0_addr, m0_wdata, m0_rdata;
    wire m0_req, m0_we;
    wire [31:0] m1_addr, m1_wdata, m1_rdata;
    wire m1_req, m1_we;

    wire [31:0] s0_addr, s0_wdata;
    wire s0_we;
    reg  [31:0] s0_rdata;

    wire [31:0] s1_addr, s1_wdata;
    wire s1_we;
    reg  [31:0] s1_rdata;

    wire [31:0] s2_addr, s2_wdata;
    wire s2_we;
    reg  [31:0] s2_rdata;

    wire [31:0] s3_addr, s3_wdata;
    wire s3_we;
    reg  [31:0] s3_rdata;

    wire [31:0] s4_addr, s4_wdata;
    wire s4_we;
    wire [31:0] s4_rdata = 32'h0;

    wire [31:0] s5_addr, s5_wdata;
    wire s5_we;
    wire [31:0] s5_rdata = 32'h0;

    wire rib_hold;
    wire jtag_halt = 1'b0;

    reg [31:0] rom_mem [0:4095];   // up to 16 KiB
    reg [31:0] ram_mem [0:16383];  // 64 KiB
    reg [31:0] gpio_regs [0:63];
    reg [31:0] sys_regs  [0:15];
    reg [31:0] base_addr;
    reg [31:0] park_pc;
    integer max_cycles;
    integer cyc;
    integer hit_ff;
    integer parked_cycles;
    integer post_park_writes;
    integer gpio_toggle_cnt;
    reg [31:0] last_gpio_odr;
    reg [4095:0] hex_file;
    reg [4095:0] dump_file;
    integer dump_base_word;
    integer dump_words;
    integer i, fd;

`ifdef FLR_TAG
    wire [3:0] m0_tag_i = 4'h0;
    wire [3:0] m0_tag_o;
    wire m0_tag_we;
    wire [3:0] s1_tag_i = 4'h0;
    wire [3:0] s1_tag_o;
    wire s1_tag_we;
    tinyriscv u_cpu (
        .clk(clk), .rst(rst),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_i(m0_rdata), .rib_ex_data_o(m0_wdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_o(m0_tag_o), .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .jtag_reg_addr_i(5'h0), .jtag_reg_data_i(32'h0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(jtag_halt), .int_i(8'h0)
    );
    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(s1_rdata), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(s1_tag_i), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(s3_rdata), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(s4_rdata), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(s5_rdata), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold)
    );
`else
    tinyriscv u_cpu (
        .clk(clk), .rst(rst),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_i(m0_rdata), .rib_ex_data_o(m0_wdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .jtag_reg_addr_i(5'h0), .jtag_reg_data_i(32'h0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(jtag_halt), .int_i(8'h0)
    );
    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(s1_rdata), .s1_we_o(s1_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(s3_rdata), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(s4_rdata), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(s5_rdata), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold)
    );
`endif

    // ROM s0 (0x0xxxxxxx)
    always @(*) begin
        if (s0_addr >= base_addr && (s0_addr - base_addr) < 32'h4000)
            s0_rdata = rom_mem[(s0_addr - base_addr) >> 2];
        else
            s0_rdata = 32'hFFFFFFFF;
    end
    // RAM s1 (0x1xxxxxxx in standard rib, or 0x2xxxxxxx mapped via s2!)
    // In tinyriscv rib.v: slave_0=0x0, slave_1=0x1, slave_2=0x2(ram/timer), slave_3=0x3, slave_4=0x4(gpio/sysctrl)
    // Wait: let's map 0x20000000..0x2000FFFF to s2! And 0x40000000.. to s4?
    // In tinyriscv rib.v, s2 handles 0x2xxxxxxx and strips top nibble [31:28] -> s2_addr is 0x00000000..0x0000FFFF!
    always @(*) begin
        s1_rdata = 32'h0;
        if (s2_addr < 32'h00010000)
            s2_rdata = ram_mem[s2_addr[15:2]];
        else
            s2_rdata = 32'h0;
        s3_rdata = 32'h0;
    end

    always @(posedge clk) begin
        if (rst) begin
            if (s2_we && s2_addr < 32'h00010000) begin
                ram_mem[s2_addr[15:2]] <= s2_wdata;
                if (parked_cycles > 0) post_park_writes <= post_park_writes + 1;
            end
            // Intercept MMIO writes/reads directly on m0 for 0x40000200 / 0x40021800
            if (m0_req && m0_we && m0_addr >= 32'h40000200 && m0_addr < 32'h40000300) begin
                if (((m0_addr - 32'h40000200) >> 2) == 1) begin
                    if ((m0_wdata & 1) != (last_gpio_odr & 1)) gpio_toggle_cnt <= gpio_toggle_cnt + 1;
                    last_gpio_odr <= m0_wdata;
                end
                gpio_regs[(m0_addr - 32'h40000200) >> 2] <= m0_wdata;
            end
        end
    end

    initial begin
        for (i = 0; i < 4096; i = i + 1) rom_mem[i] = 32'hFFFFFFFF;
        for (i = 0; i < 16384; i = i + 1) ram_mem[i] = 32'h0;
        for (i = 0; i < 64; i = i + 1) gpio_regs[i] = 32'h0;
        for (i = 0; i < 16; i = i + 1) sys_regs[i] = 32'h0;

        base_addr = 32'h0;
        park_pc = 32'h1F4;
        max_cycles = 5000000;
        dump_base_word = 0;
        dump_words = 0;
        dump_file = "";
        if (!$value$plusargs("HEX=%s", hex_file)) begin
            $display("RTL_ERR NO_HEX");
            $finish;
        end
        $readmemh(hex_file, rom_mem);
        void'($value$plusargs("BASE=%h", base_addr));
        void'($value$plusargs("PARK=%h", park_pc));
        void'($value$plusargs("MAXCYC=%d", max_cycles));
        void'($value$plusargs("DUMP=%s", dump_file));
        void'($value$plusargs("DUMP_OFF_W=%d", dump_base_word));
        void'($value$plusargs("DUMP_WORDS=%d", dump_words));

        hit_ff = 0;
        parked_cycles = 0;
        post_park_writes = 0;
        gpio_toggle_cnt = 0;
        last_gpio_odr = 0;
        cyc = 0;

        rst = 0;
        #45;
        // Force initial PC to base_addr and ra=0x4C80688A right at release
        force u_cpu.u_pc_reg.pc_o = base_addr;
        u_cpu.u_regs.regs[1] = 32'h4C80688A;
        rst = 1;
        @(posedge clk);
        release u_cpu.u_pc_reg.pc_o;

        while (cyc < max_cycles && parked_cycles < 120) begin
            @(posedge clk);
            cyc = cyc + 1;
            if (m1_rdata == 32'hFFFFFFFF && u_cpu.u_pc_reg.pc_o >= base_addr) begin
                hit_ff = hit_ff + 1;
            end
            if (u_cpu.u_pc_reg.pc_o == (base_addr + park_pc)) begin
                parked_cycles = parked_cycles + 1;
            end
        end

        $display("RTL_DONE cyc=%0d parked=%0d hit_ff=%0d post_park_wr=%0d gpio_toggles=%0d final_pc=0x%08x ra=0x%08x",
                 cyc, parked_cycles, hit_ff, post_park_writes, gpio_toggle_cnt, u_cpu.u_pc_reg.pc_o, u_cpu.u_regs.regs[1]);
        for (i = 0; i < 32; i = i + 1) begin
            $display("MB[%0d]=0x%08x", i, ram_mem[(32'hF000 >> 2) + i]);
        end
        for (i = 0; i < 32; i = i + 1) begin
            $display("EX[%0d]=0x%08x", i, ram_mem[(32'hF100 >> 2) + i]);
        end
        if (dump_words > 0) begin
            fd = $fopen(dump_file, "w");
            for (i = 0; i < dump_words; i = i + 1) begin
                $fwrite(fd, "%08x\n", ram_mem[dump_base_word + i]);
            end
            $fclose(fd);
        end
        $finish;
    end
endmodule
"""


def compile_dual_rtl_vvp():
    bin_dir = WORK / "tools"
    bin_dir.mkdir(parents=True, exist_ok=True)
    tb = bin_dir / "tb_cy63300_batch2.v"
    if not tb.exists() or tb.read_text(encoding="utf-8") != TB_DUAL_RTL_V:
        tb.write_text(TB_DUAL_RTL_V, encoding="utf-8")

    vvps = {}
    for name, rtl_root, extra in [
        ("tinyriscv_std", RTL_STD, []),
        ("fanglongrui_tag", RTL_TAG, ["-DFLR_TAG"]),
    ]:
        out_vvp = bin_dir / f"sim_{name}.vvp"
        vvps[name] = out_vvp
        if out_vvp.exists() and out_vvp.stat().st_mtime >= tb.stat().st_mtime:
            continue
        core_files = sorted((rtl_root / "core").glob("*.v"))
        utils_files = sorted((rtl_root / "utils").glob("*.v")) if (rtl_root / "utils").exists() else []
        extra_files = []
        if (rtl_root / "perips" / "plm.v").exists():
            extra_files.append(rtl_root / "perips" / "plm.v")
        inc_flags = ["-I", str(rtl_root / "core")]
        if (rtl_root / "utils").exists():
            inc_flags += ["-I", str(rtl_root / "utils")]
        cmd = ["iverilog", "-g2012"] + inc_flags + extra + ["-o", str(out_vvp), str(tb)] + [str(f) for f in core_files + utils_files + extra_files]
        run_cmd(cmd, timeout=120)
    return vvps


def run_rtl(vvp: pathlib.Path, hex_path: pathlib.Path, base: int, park_off: int, max_cyc: int = 5000000,
            dump_path: pathlib.Path = None, dump_off_w: int = 0x1000, dump_words: int = 0):
    cmd = [
        "vvp", str(vvp),
        f"+HEX={hex_path.as_posix()}",
        f"+BASE={base:x}",
        f"+PARK={park_off:x}",
        f"+MAXCYC={max_cyc}",
    ]
    if dump_path is not None and dump_words > 0:
        cmd.extend([f"+DUMP={dump_path.as_posix()}", f"+DUMP_OFF_W={dump_off_w}", f"+DUMP_WORDS={dump_words}"])
    out = run_cmd(cmd, timeout=3600)
    m = re.search(
        r"RTL_DONE cyc=(\d+) parked=(\d+) hit_ff=(\d+) post_park_wr=(\d+) gpio_toggles=(\d+) final_pc=(0x[0-9a-f]+) ra=(0x[0-9a-f]+)",
        out,
    )
    if not m:
        raise RuntimeError(f"RTL output missing RTL_DONE:\n{out[-1500:]}")
    mb = {int(x.group(1)): int(x.group(2), 16) for x in re.finditer(r"MB\[(\d+)\]=(0x[0-9a-f]+)", out)}
    ex = {int(x.group(1)): int(x.group(2), 16) for x in re.finditer(r"EX\[(\d+)\]=(0x[0-9a-f]+)", out)}
    return {
        "ok": (int(m.group(2)) >= 120 and int(m.group(3)) == 0 and int(m.group(4)) == 0),
        "ok_c": (int(m.group(2)) >= 120 and int(m.group(4)) == 0),
        "cyc": int(m.group(1)),
        "parked": int(m.group(2)),
        "hit_ff": int(m.group(3)),
        "post_park_wr": int(m.group(4)),
        "gpio_toggles": int(m.group(5)),
        "final_pc": m.group(6),
        "ra": m.group(7),
        "mb": mb,
        "ex": ex,
    }


def load_hex_dump_bytes(dump_path: pathlib.Path) -> bytes:
    words = [int(ln.strip(), 16) for ln in dump_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return struct.pack(f"<{len(words)}I", *words)

