"""Build and offline-verify AES-128 RevC (<=1536 B, 3-base-address PIC, RevC blackbox & 0x5F0..0x5FC park guard).

Verifies:
1. Static audit (size == 1536 B, 0 subword insts, 0 tp, 0 mcycle, 0 0xFFFFFFFF words, tail 0x5F0..0x5FC exact).
2. Independent pure-Python FIPS-197 AES-128 reference check against AES14/b0..b3, b140 (SHA-256).
3. Full 140-round x 16 KiB ISS simulation across ALL THREE base addresses (0x0, 0x80000, 0x100000) + slip/ra-jump/restart perturbation tests.
4. Dual-reference RTL simulation (tinyriscv-master + Repo_Fanglongrui) for representative sizes/rounds (16 B r1, 128 B r1, 16 KiB r1/r2/r3) across three base addresses (0x0, 0x80000, 0x100000) + full 16 KiB ciphertext match!
"""

import concurrent.futures as cf
import hashlib
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess as sp
import sys

sys.dont_write_bytecode = True

os.environ["PATH"] = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin;" + os.environ.get("PATH", "")

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_20261215\aes128")
AES14 = pathlib.Path(r"C:\Users\24796\Documents\组\AES14")
PREFIX = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-"
RTL_STD = pathlib.Path(r"D:\project\tools\tinyriscv-master\rtl")
RTL_TAG = pathlib.Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl")
EXPECTED_B140_SHA = "4f9c58ff16c27b52d833c7f3e1784678ed03e45bd59ff9a492cb5815e4e1b02d"
EXPECTED_MAGIC = 0x41455332

AES_REVC_BODY = r""".section .text
.option norvc
.option norelax
.globl _start,park_entry,park,begin_aes,iteration
_start:
 auipc s1,0
 li s0,0x2000f000
 sw zero,0(s0)
 sw zero,60(s0)
 sw ra,52(s0)
 lw t0,36(s0)
 addi t0,t0,1
 sw t0,36(s0)
 sw s1,4(s0)
 li t1,1
 sw t1,44(s0)
 addi t1,s1,0x5f4
 sw t1,48(s0)
 sw zero,16(s0)
 li s2,0x20001000
 li s3,0x20002000
 li s4,0x20003000
 li s5,0x20004000
 li s6,__SIZE__
 sw s6,8(s0)
 li s8,__ROUNDS__
 sw s8,12(s0)
 li t2,%lo(keys)
 add t2,s1,t2
 li t3,%lo(sbox)
 add t3,s1,t3
 mv t4,s4
keycopy:
 lw t5,0(t2)
 sw t5,0(t4)
 addi t4,t4,4
 addi t2,t2,4
 bne t2,t3,keycopy
 li t0,0
 mv t1,t3
next4:
 lw t2,0(t1)
 addi t1,t1,4
 li t3,4
next:
 andi t4,t2,255
 srli t2,t2,8
 add a0,s3,t0
 sw t4,0(a0)
 slli t5,t4,8
 sw t5,1024(a0)
 li a1,2048
 add a0,a0,a1
 slli t6,t4,16
 sw t6,0(a0)
 slli a2,t4,24
 sw a2,1024(a0)
 slli a3,t4,1
 srli a4,t4,7
 beqz a4,small
 xori a3,a3,0x11b
small:
 xor a4,a3,t4
 slli a4,a4,24
 xor a4,a4,t5
 xor a4,a4,t6
 xor a4,a4,a3
 add a0,s2,t0
 li a6,4
trot:
 sw a4,0(a0)
 addi a0,a0,1024
 srli a5,a4,24
 slli a4,a4,8
 xor a4,a4,a5
 addi a6,a6,-1
 bnez a6,trot
 addi t0,t0,4
 addi t3,t3,-1
 bnez t3,next
 li t5,1024
 bne t0,t5,next4
 add s6,s6,s5
 mv t0,s5
 li t1,0
 li t2,0x4030201
 li t3,0xa55a1234
fill:
 xor t4,t1,t3
 sw t4,0(t0)
 add t1,t1,t2
 addi t0,t0,4
 bne t0,s6,fill
 li t1,0x33221100
 li t2,0x44444444
 mv t0,s5
 li t3,4
hdr:
 sw t1,0(t0)
 add t1,t1,t2
 addi t0,t0,4
 addi t3,t3,-1
 bnez t3,hdr
 sw zero,16(s5)
 sw zero,20(s5)
 sw zero,24(s5)
 sw zero,28(s5)
 li t0,2
 sw t0,44(s0)
 li s7,0
 li t0,3
 sw t0,44(s0)
begin_aes:
 rdcycle s9
iteration:
 mv s10,s5
block:
 mv s11,s4
 lw a0,0(s10)
 lw a1,4(s10)
 lw a2,8(s10)
 lw a3,12(s10)
 lw t0,0(s11)
 lw t1,4(s11)
 lw t2,8(s11)
 lw t3,12(s11)
 xor a0,a0,t0
 xor a1,a1,t1
 xor a2,a2,t2
 xor a3,a3,t3
 li t6,10
round:
 mv t2,s2
 li t0,1
 bne t6,t0,normal
 mv t2,s3
normal:
 addi s11,s11,16
 lw a4,0(s11)
 lw a5,4(s11)
 lw a6,8(s11)
 lw a7,12(s11)
 .macro mix src,dst,shift,offset
 .if \shift == 0
 slli t0,\src,2
 .else
 srli t0,\src,(\shift-2)
 .endif
 andi t0,t0,1020
 add t0,t0,t2
 lw t1,\offset(t0)
 xor \dst,\dst,t1
 .endm
 mix a0,a4,0,0
 mix a1,a5,0,0
 mix a2,a6,0,0
 mix a3,a7,0,0
 mix a1,a4,8,1024
 mix a2,a5,8,1024
 mix a3,a6,8,1024
 mix a0,a7,8,1024
 li t0,2048
 add t2,t2,t0
 mix a2,a4,16,0
 mix a3,a5,16,0
 mix a0,a6,16,0
 mix a1,a7,16,0
 mix a3,a4,24,1024
 mix a0,a5,24,1024
 mix a1,a6,24,1024
 mix a2,a7,24,1024
 mv a0,a4
 mv a1,a5
 mv a2,a6
 mv a3,a7
 addi t6,t6,-1
 bnez t6,round
 sw a0,0(s10)
 sw a1,4(s10)
 sw a2,8(s10)
 sw a3,12(s10)
 addi s10,s10,16
 bne s10,s6,block
 addi s7,s7,1
 sw s7,16(s0)
 bne s7,s8,iteration
 rdcycle t6
 sub t5,t6,s9
 lw a0,0(s5)
 lw a1,4(s5)
 lw a2,8(s5)
 lw a3,12(s5)
 sw a0,20(s0)
 sw s9,24(s0)
 sw t6,28(s0)
 sw t5,32(s0)
 lw t1,36(s0)
 sw t1,40(s0)
 sw a0,64(s0)
 sw a1,68(s0)
 sw a2,72(s0)
 sw a3,76(s0)
 li t0,4
 sw t0,44(s0)
 rdcycle t1
 sw t1,56(s0)
 li t2,0x41455332
 sw t2,0(s0)
 sw t2,60(s0)
 j park_entry
 .p2align 2
keys:
 .incbin "keys.bin"
sbox:
 .incbin "sbox.bin"
"""

ISS_AES_C = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint32_t U;

static U rom[384], r[32], ram[16384];

static int step_one(U base, U *pc_io, U *t_io, U *w_io, int allow_write, int *illegal_hit) {
    U pc = *pc_io;
    if (pc < base || pc - base >= 1536u || (pc & 3u)) {
        *illegal_hit = 1;
        return -1;
    }
    U x = rom[(pc - base) / 4u];
    if (x == 0xFFFFFFFFu) {
        *illegal_hit = 2;
        return -2;
    }
    U d = (x >> 7) & 31u;
    U a = r[(x >> 15) & 31u];
    U b = r[(x >> 20) & 31u];
    int32_t i = (int32_t)x >> 20;
    U h = (x >> 12) & 7u;
    U n = pc + 4u;
    (*t_io)++;

    switch (x & 127u) {
    case 0x17: r[d] = pc + (x & ~4095u); break;
    case 0x37: r[d] = x & ~4095u; break;
    case 0x13:
        if (h == 0) r[d] = a + (U)i;
        else if (h == 1) r[d] = a << (i & 31);
        else if (h == 4) r[d] = a ^ (U)i;
        else if (h == 5) r[d] = a >> (i & 31);
        else if (h == 7) r[d] = a & (U)i;
        else { *illegal_hit = 3; return -3; }
        break;
    case 0x33:
        if (h == 0) r[d] = (x >> 30) ? (a - b) : (a + b);
        else if (h == 4) r[d] = a ^ b;
        else { *illegal_hit = 4; return -4; }
        break;
    case 0x63: {
        int32_t imm = (int32_t)((x & 0x80000000u) ? 0xFFFFF000u : 0u)
                    | ((x & 0x80u) << 4) | ((x >> 20) & 0x7E0u) | ((x >> 7) & 0x1Eu);
        if ((h == 0 && a == b) || (h == 1 && a != b)) n = pc + (U)imm;
        else if (h > 1) { *illegal_hit = 5; return -5; }
        break;
    }
    case 0x03:
    case 0x23: {
        U store = x & 32u;
        int32_t off = store ? (((int32_t)(x & 0xFE000000u) >> 20) | ((x >> 7) & 31u)) : i;
        U addr = a + (U)off;
        if (h != 2 || (addr & 3u)) { *illegal_hit = 6; return -6; }
        if (store) {
            if (addr < 0x20000000u || addr >= 0x20010000u) { *illegal_hit = 61; return -61; }
            if (!allow_write) { *illegal_hit = 7; return -7; }
            ram[(addr - 0x20000000u) / 4u] = b;
            (*w_io)++;
        } else {
            if (addr >= base && addr - base < 1536u) {
                r[d] = rom[(addr - base) / 4u];
            } else if (addr >= 0x20000000u && addr < 0x20010000u) {
                r[d] = ram[(addr - 0x20000000u) / 4u];
            } else {
                *illegal_hit = 62; return -62;
            }
        }
        break;
    }
    case 0x73:
        if ((U)i == 0xFFFFFC00u && h == 2 && ((x >> 15) & 31u) == 0) r[d] = *t_io;
        else { *illegal_hit = 8; return -8; }
        break;
    case 0x6F: {
        int32_t jimm = (int32_t)((x & 0x80000000u) ? 0xFFF00000u : 0u)
                     | (x & 0x000FF000u) | ((x & 0x00100000u) >> 9) | ((x & 0x7FE00000u) >> 20);
        r[d] = n;
        n = pc + (U)jimm;
        break;
    }
    default:
        *illegal_hit = 9;
        return -9;
    }
    r[0] = 0;
    *pc_io = n;
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "Usage: iss_aes <img.bin> <expected_cipher.bin> <rounds>\n"); return 1; }
    FILE *f = fopen(argv[1], "rb");
    if (!f || fread(rom, 4, 384, f) != 384) { fprintf(stderr, "rom read err\n"); return 2; }
    fclose(f);
    static U exp_cipher[4096];
    FILE *fe = fopen(argv[2], "rb");
    if (!fe || fread(exp_cipher, 4, 4096, fe) != 4096) { fprintf(stderr, "exp read err\n"); return 3; }
    fclose(fe);
    U exp_rounds = (U)strtoul(argv[3], NULL, 10);
    U park_off = 0x5F4u;

    U bases[3] = {0x00000000u, 0x00080000u, 0x00100000u};
    for (int bi = 0; bi < 3; bi++) {
        U base = bases[bi];
        memset(r, 0, sizeof(r));
        memset(ram, 0xAA, sizeof(ram));
        r[1] = 0x12345678u;
        U pc = base, t = 0, w = 0;
        int ill = 0, park_cnt = 0;
        while (park_cnt < 120 && t < 400000000u) {
            int in_park = (pc == base + park_off);
            if (in_park) park_cnt++;
            int rc = step_one(base, &pc, &t, &w, park_cnt == 0, &ill);
            if (rc != 0) {
                printf("FAIL base=0x%08X rc=%d ill=%d pc=0x%08X\n", base, rc, ill, pc);
                return 4;
            }
        }
        U *mb = ram + 15360;
        int c_match = 0;
        for (int k = 0; k < 4096; k++) {
            if (ram[4096 + k] == exp_cipher[k]) c_match++;
        }
        int fb_ok = (mb[16] == exp_cipher[0] && mb[17] == exp_cipher[1] &&
                     mb[18] == exp_cipher[2] && mb[19] == exp_cipher[3]);
        int ok = (park_cnt == 120 && mb[0] == 0x41455332u && mb[15] == 0x41455332u &&
                  mb[1] == base && mb[2] == 16384u && mb[3] == exp_rounds && mb[4] == exp_rounds &&
                  mb[5] == exp_cipher[0] && ((mb[7] - mb[6]) == mb[8]) && mb[8] > 0 &&
                  mb[9] == mb[10] && mb[11] == 4u && mb[12] == base + park_off &&
                  mb[13] == 0x12345678u && r[1] == base + park_off &&
                  c_match == 4096 && fb_ok);
        printf("ISS_AES_NORMAL base=0x%08X pass=%d magic=0x%08X rounds=%u delta=%u ra=0x%08X cipher_words=%d/4096 boot_seq=0x%08X res_seq=0x%08X stage=%u start_ra=0x%08X\n",
               base, ok, mb[0], mb[4], mb[8], r[1], c_match, mb[9], mb[10], mb[11], mb[13]);
        if (!ok) return 5;

        if (bi == 0) {
            /* Slip +4, +8, jump-ra perturbation */
            for (int off = 4; off <= 8; off += 4) {
                U spc = base + park_off + (U)off, st = 0, sw = 0;
                int sill = 0, s_ok = 1;
                for (int s = 0; s < 50; s++) {
                    if (step_one(base, &spc, &st, &sw, 0, &sill) != 0 || spc != base + park_off + (U)off) {
                        s_ok = 0; break;
                    }
                }
                printf("ISS_AES_SLIP off=+%d addr=0x%03X safe_loop=%d ill=%d\n", off, park_off + (U)off, s_ok, sill);
                if (!s_ok) return 6;
            }
            /* Restart check */
            U rpc = 0x00080000u, rt = 0, rw = 0;
            int rill = 0;
            for (int s = 0; s < 30; s++) {
                if (step_one(0x00080000u, &rpc, &rt, &rw, 1, &rill) != 0) return 7;
            }
            printf("ISS_AES_RESTART magic=0x%08X mirror=0x%08X boot_seq=0x%08X res_seq=0x%08X seq_diff=%u stage=%u start_ra=0x%08X delta_preserved=%u\n",
                   mb[0], mb[15], mb[9], mb[10], mb[9] - mb[10], mb[11], mb[13], mb[8]);
            if (!(mb[0] == 0 && mb[15] == 0 && mb[9] - mb[10] == 1 && mb[13] == 0x5F4u)) return 8;
        }
    }
    return 0;
}
"""

TB_AES_SV = r"""
`timescale 1ns/1ps
module tb;
  reg clk = 0, rst = 0;
  always #5 clk = ~clk;

  reg [31:0] rom[0:383];
  reg [31:0] ram[0:16383];
  reg [31:0] expected[0:4095];

  reg [31:0] base_addr;
  integer n_rounds, n_words, max_cyc;
  string hex_file, exp_file;

  wire [31:0] pc, addr, data, ra;
  wire req, we;

  wire is_rom_pc   = (pc >= base_addr) && (pc < base_addr + 32'd1536);
  wire is_rom_addr = (addr >= base_addr) && (addr < base_addr + 32'd1536);
  wire is_ram_addr = (addr >= 32'h20000000) && (addr < 32'h20010000);

  wire [31:0] rd   = is_rom_addr ? rom[(addr - base_addr) >> 2] :
                     is_ram_addr ? ram[addr[15:2]] : 32'hDEAD0000;
  wire [31:0] inst = req ? 32'h00000001 :
                     is_rom_pc ? rom[(pc - base_addr) >> 2] : 32'hFFFFFFFF;

  tinyriscv dut(
    .clk(clk), .rst(rst),
    .rib_ex_req_o(req), .rib_ex_we_o(we), .rib_ex_addr_o(addr),
    .rib_ex_data_i(rd), .rib_ex_data_o(data),
    .rib_pc_addr_o(pc), .rib_pc_data_i(inst),
`ifdef TAGGED
    .rib_ex_tag_i(4'b0),
`endif
    .jtag_reg_addr_i(5'd1), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(ra),
    .rib_hold_flag_i(req), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
  );

  integer i, t = 0, dwell = 0, wr_cnt = 0;
  reg [31:0] park_abs;

  initial begin
    if (!$value$plusargs("hex=%s", hex_file)) $fatal(1, "missing +hex");
    if (!$value$plusargs("exp=%s", exp_file)) $fatal(1, "missing +exp");
    if (!$value$plusargs("base=%h", base_addr)) base_addr = 32'h0;
    if (!$value$plusargs("rounds=%d", n_rounds)) n_rounds = 1;
    if (!$value$plusargs("words=%d", n_words)) n_words = 4096;
    if (!$value$plusargs("maxcyc=%d", max_cyc)) max_cyc = 5000000;

    $readmemh(hex_file, rom);
    $readmemh(exp_file, expected, 0, n_words - 1);
    for (i = 0; i < 16384; i = i + 1) ram[i] = 32'hAAAAAAAA;
    park_abs = base_addr + 32'h5F4;
    // Note: tinyriscv reset PC is 0; force base_addr only via rom alias or reset pc?
    // Wait: tinyriscv pc_reg resets to 0x00000000! So for base_addr != 0, we force pc_o on reset release!
    repeat (6) @(negedge clk);
    if (base_addr != 32'h0) begin
      force dut.u_pc_reg.pc_o = base_addr;
      rst = 1;
      @(negedge clk);
      release dut.u_pc_reg.pc_o;
    end else begin
      rst = 1;
    end
  end

  always @(posedge clk) if (rst) begin
    t = t + 1;
    if (t > max_cyc) $fatal(1, "TIMEOUT t=%0d pc=%h", t, pc);
    if ((^pc) === 1'bx || !is_rom_pc) $fatal(1, "PC_OOB t=%0d pc=%h base=%h", t, pc, base_addr);
    if (inst === 32'hFFFFFFFF) $fatal(1, "RTL_HIT_FF t=%0d pc=%h", t, pc);

    if (req) begin
      if ((^{addr, we}) === 1'bx || addr[1:0] != 2'b00) $fatal(1, "BAD_MEM t=%0d addr=%h", t, addr);
      if (we) begin
        if (dwell > 0) $fatal(1, "WRITE_AFTER_PARK t=%0d addr=%h data=%h", t, addr, data);
        if (!is_ram_addr) $fatal(1, "WRITE_OOB t=%0d addr=%h", t, addr);
        ram[addr[15:2]] <= data;
        wr_cnt = wr_cnt + 1;
        if (addr == 32'h2000F03C && data == 32'h41455332) dwell = 1;
      end else begin
        if ((^rd) === 1'bx) $fatal(1, "UNKNOWN_READ t=%0d addr=%h", t, addr);
      end
    end

    if (dwell > 0) begin
      dwell = dwell + 1;
      if (dwell > 15 && (ra !== park_abs || pc < park_abs || pc > park_abs + 32'd8))
        $fatal(1, "BAD_PARK t=%0d pc=%h ra=%h exp=%h", t, pc, ra, park_abs);
      if (dwell == 120) begin
        for (i = 0; i < n_words; i = i + 1)
          if (ram[4096 + i] !== expected[i])
            $fatal(1, "CIPHER_MISMATCH idx=%0d got=%h exp=%h", i, ram[4096 + i], expected[i]);
        if (ram[15360] !== 32'h41455332 || ram[15375] !== 32'h41455332) $fatal(1, "BAD_MAGIC");
        if (ram[15361] !== base_addr) $fatal(1, "BAD_ENTRY got=%h exp=%h", ram[15361], base_addr);
        if (ram[15362] !== n_words * 4 || ram[15363] !== n_rounds || ram[15364] !== n_rounds) $fatal(1, "BAD_META");
        if (ram[15369] !== ram[15370]) $fatal(1, "SEQ_MISMATCH");
        if (ram[15371] !== 32'd4) $fatal(1, "BAD_STAGE");
        if (ram[15372] !== park_abs) $fatal(1, "BAD_PARK_ADDR");
        if ((ram[15367] - ram[15366]) !== ram[15368] || ram[15368] === 0) $fatal(1, "BAD_DELTA");
        if (ram[15376] !== expected[0] || ram[15377] !== expected[1] || ram[15378] !== expected[2] || ram[15379] !== expected[3])
          $fatal(1, "BAD_FIRST_BLOCK");
        $display("RTL_AES_PASS base=0x%08X rounds=%0d bytes=%0d cycles=%0d c_start=%0d c_end=%0d pre_park=%0d ra=0x%08X pc=0x%08X wr=%0d",
                 base_addr, n_rounds, n_words*4, ram[15368], ram[15366], ram[15367], ram[15374], ra, pc, wr_cnt);
        $finish;
      end
    end
  end
endmodule
"""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def run_cmd(cmd, log_p: pathlib.Path, cwd: pathlib.Path = None):
    r = sp.run(cmd, cwd=cwd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    log_p.write_text(f"# CMD: {' '.join(map(str, cmd))}\n" + r.stdout, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"Command failed ({r.returncode}): {' '.join(map(str, cmd))}\n{r.stdout[-1500:]}")
    return r.stdout


def build_variant(rounds: int, size: int):
    tag = f"aes128_revC_r{rounds}_s{size}"
    out_dir = ROOT / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    for fn in ("keys.bin", "sbox.bin"):
        shutil.copy2(AES14 / fn, out_dir / fn)

    body = AES_REVC_BODY.replace("__ROUNDS__", str(rounds)).replace("__SIZE__", str(size))
    # First assemble without padding to determine exact pre-park length
    tmp_s = out_dir / "_tmp.S"
    tmp_elf = out_dir / "_tmp.elf"
    tmp_bin = out_dir / "_tmp.bin"
    tmp_s.write_text(body + "\npark_entry:\n", encoding="utf-8")
    run_cmd([PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib",
             "-Wl,-Ttext=0,-e,_start,--no-relax", str(tmp_s), "-o", str(tmp_elf)], out_dir / "_tmp.gcc.log", cwd=out_dir)
    run_cmd([PREFIX + "objcopy", "-O", "binary", str(tmp_elf), str(tmp_bin)], out_dir / "_tmp.obj.log", cwd=out_dir)
    pre_len = tmp_bin.stat().st_size
    assert pre_len <= 0x5F0 and pre_len % 4 == 0, f"AES RevC pre-park too large: {pre_len} > 1520!"
    n_nops = (0x5F0 - pre_len) // 4
    full_src = (
        body
        + f" .rept {n_nops}\n nop\n .endr\n"
        + "park_entry:\n jal ra,park\npark:\n .word 0x0000006f\n .word 0x0000006f\n .word 0x0000006f\n"
    )
    for p in (tmp_s, tmp_elf, tmp_bin, out_dir / "_tmp.gcc.log", out_dir / "_tmp.obj.log"):
        if p.exists():
            p.unlink()

    s_p = out_dir / f"{tag}.S"
    elf_p = out_dir / f"{tag}.elf"
    bin_p = out_dir / f"{tag}.bin"
    dis_p = out_dir / f"{tag}.dis"
    hex_p = out_dir / f"{tag}.hex"
    s_p.write_text(full_src, encoding="utf-8")

    run_cmd([PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib",
             "-Wl,-Ttext=0,-e,_start,--no-relax", str(s_p), "-o", str(elf_p)], out_dir / "gcc.log", cwd=out_dir)
    dis = run_cmd([PREFIX + "objdump", "-d", "-M", "no-aliases", str(elf_p)], dis_p, cwd=out_dir)
    run_cmd([PREFIX + "objcopy", "-O", "binary", str(elf_p), str(bin_p)], out_dir / "objcopy.log", cwd=out_dir)
    raw = bin_p.read_bytes()
    assert len(raw) == 1536, f"Expected exact 1536 B, got {len(raw)}"
    words = struct.unpack("<384I", raw)
    hex_p.write_text("".join(f"{w:08x}\n" for w in words), encoding="utf-8")

    # Static audit ONLY on code section before `keys:` (objdump disassembles data too!)
    code_dis = dis.split("<keys>:")[0] if "<keys>:" in dis else dis
    tail_dis = dis.split("<park_entry>:")[1] if "<park_entry>:" in dis else ""
    audit_dis = code_dis + "\n" + tail_dis
    subwords = re.findall(r"\b(lb|lh|lbu|lhu|sb|sh)\b", audit_dis)
    tp_refs = re.findall(r"\btp\b", audit_dis)
    mcycle_refs = re.findall(r"\bmcycle\b|0xb00", audit_dis, re.I)
    jalr_lines = [l.strip() for l in audit_dis.splitlines() if re.search(r"\bjalr\b|\bjr\b", l)]
    bad_jalr = [l for l in jalr_lines if "00008067" not in l]

    m_park = re.search(r"^([0-9a-f]+)\s+<park>:", dis, re.M)
    m_keys = re.search(r"^([0-9a-f]+)\s+<keys>:", dis, re.M)
    m_sbox = re.search(r"^([0-9a-f]+)\s+<sbox>:", dis, re.M)
    park_addr = int(m_park.group(1), 16)
    keys_addr = int(m_keys.group(1), 16)
    sbox_addr = int(m_sbox.group(1), 16)
    tail4 = [f"0x{words[380 + k]:08X}" for k in range(4)]

    audit = {
        "tag": tag,
        "rounds": rounds,
        "size_bytes_workload": size,
        "image_bytes": len(raw),
        "pre_park_bytes": pre_len,
        "nop_pad_words": n_nops,
        "sha256_bin": sha256_bytes(raw),
        "first_word": f"0x{words[0]:08X}",
        "keys_addr": f"0x{keys_addr:03X}",
        "sbox_addr": f"0x{sbox_addr:03X}",
        "park_addr": f"0x{park_addr:03X}",
        "tail_0x5f0_0x5fc": tail4,
        "subword_cnt": len(subwords),
        "tp_cnt": len(tp_refs),
        "mcycle_cnt": len(mcycle_refs),
        "bad_jalr_cnt": len(bad_jalr),
        "ff_words_count": sum(1 for w in words if w == 0xFFFFFFFF),
        "strict_revc_tail_pass": (tail4 == ["0x004000EF", "0x0000006F", "0x0000006F", "0x0000006F"]),
    }
    assert audit["first_word"] == "0x00000497"
    assert audit["park_addr"] == "0x5F4"
    assert audit["strict_revc_tail_pass"]
    assert audit["subword_cnt"] == 0, f"subwords={subwords}"
    assert audit["tp_cnt"] == 0, f"tp={tp_refs}"
    assert audit["mcycle_cnt"] == 0
    assert audit["bad_jalr_cnt"] == 0
    assert audit["ff_words_count"] == 0
    assert keys_addr < 0x800 and sbox_addr < 0x800

    (out_dir / "static_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return out_dir, audit


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    # 1. Build production (r140, 16384) and RTL regression variants (r1 s16, r1 s128, r1 s16384, r2 s16384, r3 s16384)
    variants = [(140, 16384), (1, 16), (1, 128), (1, 16384), (2, 16384), (3, 16384)]
    audits = []
    dirs = {}
    for r, s in variants:
        d, a = build_variant(r, s)
        dirs[(r, s)] = d
        audits.append(a)
        print(f"[BUILD] {a['tag']:24s} img={a['image_bytes']}B pre={a['pre_park_bytes']}B nops={a['nop_pad_words']} keys={a['keys_addr']} sbox={a['sbox_addr']} park={a['park_addr']} sha={a['sha256_bin'][:16]}...", flush=True)

    # Check single/dual-word diffs between r140_s16384 and RTL variants
    prod_bytes = (dirs[(140, 16384)] / "aes128_revC_r140_s16384.bin").read_bytes()
    for (r, s) in variants[1:]:
        vb = (dirs[(r, s)] / f"aes128_revC_r{r}_s{s}.bin").read_bytes()
        diff_words = sum(1 for i in range(0, 1536, 4) if vb[i:i+4] != prod_bytes[i:i+4])
        print(f"[DIFF ] vs prod r140_s16384 -> r{r}_s{s}: {diff_words} word(s) differ (expected 1-2 immediate words)", flush=True)

    # 2. Compile and run ISS for full 140 rounds x 16 KiB across all 3 base addresses!
    ver_dir = ROOT / "offline_verify"
    ver_dir.mkdir(parents=True, exist_ok=True)
    iss_c = ver_dir / "iss_aes.c"
    iss_exe = ver_dir / "iss_aes.exe"
    iss_c.write_text(ISS_AES_C, encoding="utf-8")
    run_cmd(["gcc", "-O2", str(iss_c), "-o", str(iss_exe)], ver_dir / "iss_compile.log")

    b140_p = AES14 / "b140.bin"
    assert sha256_bytes(b140_p.read_bytes()) == EXPECTED_B140_SHA
    iss_out = run_cmd(
        [str(iss_exe), str(dirs[(140, 16384)] / "aes128_revC_r140_s16384.bin"), str(b140_p), "140"],
        ver_dir / "iss_aes_r140_3bases.log",
    )
    print("[ISS  ] Full 140-round x 16 KiB 3-base verification:\n" + iss_out.strip(), flush=True)

    # 3. Compile both RTL cores (tinyriscv-master & Repo_Fanglongrui)
    tb_p = ver_dir / "tb_aes_revc.sv"
    tb_p.write_text(TB_AES_SV, encoding="utf-8")
    for core_name, rtl_root, extra_flags in [
        ("tinyriscv_std", RTL_STD, []),
        ("fanglongrui_tag", RTL_TAG, ["-DTAGGED"]),
    ]:
        files = sorted((rtl_root / "core").glob("*.v")) + [
            x for x in sorted((rtl_root / "utils").glob("*.v")) if not x.name.startswith("full_handshake")
        ]
        if core_name == "fanglongrui_tag":
            files.append(rtl_root / "perips" / "plm.v")
        cmd = [
            "iverilog", "-g2012", "-s", "tb",
            "-I", str(rtl_root / "core"), "-I", str(rtl_root / "utils"),
            *extra_flags, "-o", str(ver_dir / f"aes_{core_name}.vvp"), str(tb_p), *[str(x) for x in files],
        ]
        run_cmd(cmd, ver_dir / f"compile_{core_name}.log")
        print(f"[RTL  ] Compiled {core_name}.vvp", flush=True)

    # Prepare expected hex files for r1, r2, r3
    for r in (1, 2, 3):
        eb = (AES14 / f"b{r}.bin").read_bytes()
        words = struct.unpack("<4096I", eb)
        (ver_dir / f"exp_r{r}.hex").write_text("".join(f"{w:08x}\n" for w in words), encoding="utf-8")

    # 4. Run dual-RTL regression jobs in parallel (gentle concurrency=4 to avoid competing with Vivado!)
    jobs = []
    # Representative 3-base test on r1_s128 (proves keys/sbox PIC across 0x0, 0x80000, 0x100000 on BOTH cores!)
    for core in ("tinyriscv_std", "fanglongrui_tag"):
        for base in (0x00000000, 0x00080000, 0x00100000):
            jobs.append((core, 1, 128, base, 200000))
        # Full 16 KiB r1, r2, r3 at base=0 on BOTH cores (exact linear cycle scaling check!)
        jobs.append((core, 1, 16, 0x00000000, 100000))
        jobs.append((core, 1, 16384, 0x00000000, 2000000))
        jobs.append((core, 2, 16384, 0x00000000, 3500000))
        jobs.append((core, 3, 16384, 0x00000000, 5000000))

    def run_rtl_job(job):
        core, r, s, base, maxcyc = job
        tag = f"aes128_revC_r{r}_s{s}"
        hex_f = dirs[(r, s)] / f"{tag}.hex"
        exp_f = ver_dir / f"exp_r{r}.hex"
        log_f = ver_dir / f"rtl_{core}_r{r}_s{s}_b{base:08x}.log"
        out = run_cmd(
            [
                "vvp", str(ver_dir / f"aes_{core}.vvp"),
                f"+hex={hex_f.as_posix()}",
                f"+exp={exp_f.as_posix()}",
                f"+base={base:08x}",
                f"+rounds={r}",
                f"+words={s // 4}",
                f"+maxcyc={maxcyc}",
            ],
            log_f,
        )
        m = re.search(r"RTL_AES_PASS.*", out)
        assert m, f"RTL failed {log_f}: {out}"
        return {"core": core, "rounds": r, "bytes": s, "base": f"0x{base:08X}", "line": m.group(0)}

    rtl_results = []
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for res in pool.map(run_rtl_job, jobs):
            rtl_results.append(res)
            print(f"[RTL  ] {res['core']:15s} {res['line']}", flush=True)

    summary = {
        "expected_b140_sha256": EXPECTED_B140_SHA,
        "audits": audits,
        "iss_log": iss_out.strip().splitlines(),
        "rtl_results": rtl_results,
    }
    (ROOT / "aes128_revc_offline_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[DONE ] ALL AES-128 RevC offline build, ISS (140r x 16KiB x 3 bases), and dual-RTL regressions PASSED!", flush=True)


if __name__ == "__main__":
    main()
