"""Offline AES-128 performance error analysis (Section 12).

Compiles, verifies full ciphertext correctness (FIPS-197), counts static/dynamic instructions,
and runs RTL simulation across multiple pure-RV32I AES-128 software implementations and
memory-port models (1-port shared RIB vs 2-port independent I/D), WITHOUT touching hardware.
Optimized variants are saved strictly inside aes128/error_analysis/ (separate from formal RevC).
"""

import csv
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

PREFIX = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-"
RTL_STD = pathlib.Path(r"D:\project\tools\tinyriscv-master\rtl")
AES14 = pathlib.Path(r"C:\Users\24796\Documents\组\AES14")
OUT_DIR = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_20261215\aes128\error_analysis")

# Unrolled 10-round T-table RV32I assembly (full FIPS-197 AES-128, zero shortcuts, 128 B = 8 blocks)
# Eliminates: per-round loop branch (10x), per-round table-select branch (10x), per-round mv a0..a3 (40x),
# and hoists T0/T1/T2/T3 pointers into dedicated registers (s2, s3, t4, t5)!
AES_UNROLLED_S = r""".section .text
.option norvc
.option norelax
.globl _start
_start:
 auipc s1,0
 li s0,0x2000f000
 li s2,0x20001000
 li s3,0x20002000
 li s4,0x20003000
 li s5,0x20004000
 lui t2,%hi(keys)
 addi t2,t2,%lo(keys)
 add t2,s1,t2
 lui t3,%hi(sbox)
 addi t3,t3,%lo(sbox)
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
 li s6,128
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
 # Precompute T2=s2+2048 (t3), S2=s3+2048 (t4)
 li t0,2048
 add t3,s2,t0
 add t4,s3,t0
 rdcycle s9
 mv s10,s5
.macro mix4 tb0,tb2,s0r,s1r,s2r,s3r,d0,d1,d2,d3,koff
 lw \d0,(\koff+0)(s4)
 lw \d1,(\koff+4)(s4)
 lw \d2,(\koff+8)(s4)
 lw \d3,(\koff+12)(s4)
 slli t0,\s0r,2; andi t0,t0,1020; add t0,t0,\tb0; lw t1,0(t0); xor \d0,\d0,t1
 slli t0,\s1r,2; andi t0,t0,1020; add t0,t0,\tb0; lw t1,0(t0); xor \d1,\d1,t1
 slli t0,\s2r,2; andi t0,t0,1020; add t0,t0,\tb0; lw t1,0(t0); xor \d2,\d2,t1
 slli t0,\s3r,2; andi t0,t0,1020; add t0,t0,\tb0; lw t1,0(t0); xor \d3,\d3,t1
 srli t0,\s1r,6; andi t0,t0,1020; add t0,t0,\tb0; lw t1,1024(t0); xor \d0,\d0,t1
 srli t0,\s2r,6; andi t0,t0,1020; add t0,t0,\tb0; lw t1,1024(t0); xor \d1,\d1,t1
 srli t0,\s3r,6; andi t0,t0,1020; add t0,t0,\tb0; lw t1,1024(t0); xor \d2,\d2,t1
 srli t0,\s0r,6; andi t0,t0,1020; add t0,t0,\tb0; lw t1,1024(t0); xor \d3,\d3,t1
 srli t0,\s2r,14; andi t0,t0,1020; add t0,t0,\tb2; lw t1,0(t0); xor \d0,\d0,t1
 srli t0,\s3r,14; andi t0,t0,1020; add t0,t0,\tb2; lw t1,0(t0); xor \d1,\d1,t1
 srli t0,\s0r,14; andi t0,t0,1020; add t0,t0,\tb2; lw t1,0(t0); xor \d2,\d2,t1
 srli t0,\s1r,14; andi t0,t0,1020; add t0,t0,\tb2; lw t1,0(t0); xor \d3,\d3,t1
 srli t0,\s3r,22; andi t0,t0,1020; add t0,t0,\tb2; lw t1,1024(t0); xor \d0,\d0,t1
 srli t0,\s0r,22; andi t0,t0,1020; add t0,t0,\tb2; lw t1,1024(t0); xor \d1,\d1,t1
 srli t0,\s1r,22; andi t0,t0,1020; add t0,t0,\tb2; lw t1,1024(t0); xor \d2,\d2,t1
 srli t0,\s2r,22; andi t0,t0,1020; add t0,t0,\tb2; lw t1,1024(t0); xor \d3,\d3,t1
.endm
block:
 lw a0,0(s10); lw a1,4(s10); lw a2,8(s10); lw a3,12(s10)
 lw t0,0(s4);  lw t1,4(s4);  lw t2,8(s4);  lw t5,12(s4)
 xor a0,a0,t0; xor a1,a1,t1; xor a2,a2,t2; xor a3,a3,t5
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,16
 mix4 s2,t3,a4,a5,a6,a7,a0,a1,a2,a3,32
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,48
 mix4 s2,t3,a4,a5,a6,a7,a0,a1,a2,a3,64
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,80
 mix4 s2,t3,a4,a5,a6,a7,a0,a1,a2,a3,96
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,112
 mix4 s2,t3,a4,a5,a6,a7,a0,a1,a2,a3,128
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,144
 mix4 s3,t4,a4,a5,a6,a7,a0,a1,a2,a3,160
 sw a0,0(s10); sw a1,4(s10); sw a2,8(s10); sw a3,12(s10)
 addi s10,s10,16
 bne s10,s6,block
 rdcycle t6
 sub t5,t6,s9
 sw s9,4(s0)
 sw t6,8(s0)
 sw t5,12(s0)
 li t2,0x41455399
 sw t2,0(s0)
 jal ra,park
park:
 .word 0x0000006f
 .word 0x0000006f
 .word 0x0000006f
 .p2align 2
keys:
 .incbin "keys.bin"
sbox:
 .incbin "sbox.bin"
"""

# Clean C T-table AES-128 (word-only, zero sb/sh) to measure GCC -O1/-O2/-O3/-Os code size & RTL cycles!
AES_TTABLE_C = r"""
#include <stdint.h>

static const uint32_t SBOX[256] = {
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16
};

static inline uint32_t rdcyc(void) {
    uint32_t c;
    __asm__ volatile ("rdcycle %0" : "=r"(c));
    return c;
}

static inline uint32_t xtime(uint32_t x) {
    return ((x << 1) ^ ((x & 0x80u) ? 0x1bu : 0u)) & 0xffu;
}

static uint32_t T0[256], T1[256], T2[256], T3[256];
static uint32_t S0[256], S1[256], S2[256], S3[256];
static uint32_t RK[44];

static void aes_init_tables(void) {
    for (uint32_t i = 0; i < 256u; i++) {
        uint32_t s = SBOX[i];
        uint32_t s2 = xtime(s);
        uint32_t s3 = s2 ^ s;
        S0[i] = s;
        S1[i] = s << 8;
        S2[i] = s << 16;
        S3[i] = s << 24;
        uint32_t t0 = (s3 << 24) | (s << 16) | (s << 8) | s2;
        T0[i] = t0;
        T1[i] = (t0 << 8) | (t0 >> 24);
        T2[i] = (t0 << 16) | (t0 >> 16);
        T3[i] = (t0 << 24) | (t0 >> 8);
    }
}

static void aes_key_expand_le(void) {
    static const uint32_t rcon[10] = {1,2,4,8,16,32,64,128,0x1b,0x36};
    RK[0] = 0x03020100u; RK[1] = 0x07060504u; RK[2] = 0x0b0a0908u; RK[3] = 0x0f0e0d0cu;
    for (uint32_t i = 4; i < 44; i++) {
        uint32_t t = RK[i - 1];
        if ((i & 3u) == 0u) {
            uint32_t b0 = SBOX[(t >> 8) & 255u] ^ rcon[(i >> 2) - 1u];
            uint32_t b1 = SBOX[(t >> 16) & 255u];
            uint32_t b2 = SBOX[(t >> 24) & 255u];
            uint32_t b3 = SBOX[t & 255u];
            t = b0 | (b1 << 8) | (b2 << 16) | (b3 << 24);
        }
        RK[i] = RK[i - 4] ^ t;
    }
}

static void aes_enc_buf(uint32_t *buf, uint32_t nblocks) {
    for (uint32_t b = 0; b < nblocks; b++) {
        uint32_t *p = buf + b * 4u;
        uint32_t a0 = p[0] ^ RK[0], a1 = p[1] ^ RK[1], a2 = p[2] ^ RK[2], a3 = p[3] ^ RK[3];
        for (uint32_t r = 1; r < 10u; r++) {
            const uint32_t *k = RK + r * 4u;
            uint32_t n0 = k[0] ^ T0[a0 & 255u] ^ T1[(a1 >> 8) & 255u] ^ T2[(a2 >> 16) & 255u] ^ T3[a3 >> 24];
            uint32_t n1 = k[1] ^ T0[a1 & 255u] ^ T1[(a2 >> 8) & 255u] ^ T2[(a3 >> 16) & 255u] ^ T3[a0 >> 24];
            uint32_t n2 = k[2] ^ T0[a2 & 255u] ^ T1[(a3 >> 8) & 255u] ^ T2[(a0 >> 16) & 255u] ^ T3[a1 >> 24];
            uint32_t n3 = k[3] ^ T0[a3 & 255u] ^ T1[(a0 >> 8) & 255u] ^ T2[(a1 >> 16) & 255u] ^ T3[a2 >> 24];
            a0 = n0; a1 = n1; a2 = n2; a3 = n3;
        }
        p[0] = RK[40] ^ S0[a0 & 255u] ^ S1[(a1 >> 8) & 255u] ^ S2[(a2 >> 16) & 255u] ^ S3[a3 >> 24];
        p[1] = RK[41] ^ S0[a1 & 255u] ^ S1[(a2 >> 8) & 255u] ^ S2[(a3 >> 16) & 255u] ^ S3[a0 >> 24];
        p[2] = RK[42] ^ S0[a2 & 255u] ^ S1[(a3 >> 8) & 255u] ^ S2[(a0 >> 16) & 255u] ^ S3[a1 >> 24];
        p[3] = RK[43] ^ S0[a3 & 255u] ^ S1[(a0 >> 8) & 255u] ^ S2[(a1 >> 16) & 255u] ^ S3[a2 >> 24];
    }
}

void main_entry(void) {
    volatile uint32_t *mb = (volatile uint32_t *)0x2000F000u;
    uint32_t *buf = (uint32_t *)0x20004000u;
    uint32_t t0 = rdcyc();
    aes_init_tables();
    uint32_t t1 = rdcyc();
    aes_key_expand_le();
    uint32_t t2 = rdcyc();
    uint32_t v = 0;
    for (uint32_t i = 0; i < 32u; i++) {
        buf[i] = v ^ 0xa55a1234u;
        v += 0x04030201u;
    }
    buf[0] = 0x33221100u; buf[1] = 0x77665544u; buf[2] = 0xbbaa9988u; buf[3] = 0xffeeddccu;
    buf[4] = 0; buf[5] = 0; buf[6] = 0; buf[7] = 0;
    uint32_t c0 = rdcyc();
    aes_enc_buf(buf, 8u);
    uint32_t c1 = rdcyc();
    mb[1] = c0;
    mb[2] = c1;
    mb[3] = c1 - c0;
    mb[4] = t1 - t0;  /* table init cycles */
    mb[5] = t2 - t1;  /* key expand cycles */
    mb[0] = 0x41455399u;
    for (;;) {}
}
"""

CRT0_S = r""".section .text.init
.option norvc
.globl _start
_start:
 li sp, 0x2000EF00
 call main_entry
park:
 j park
"""

LINK_LD = r"""ENTRY(_start)
MEMORY {
  ROM (rx)  : ORIGIN = 0x00000000, LENGTH = 32K
  RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 64K
}
SECTIONS {
  .text : { *(.text.init) *(.text*) *(.rodata*) } > ROM
  .bss (NOLOAD) : { *(.bss*) *(COMMON) } > RAM
}
"""

TB_SIMPLE_SV = r"""
`timescale 1ns/1ps
module tb;
  reg clk = 0, rst = 0;
  always #5 clk = ~clk;
  reg [31:0] rom[0:8191], ram[0:16383], expected[0:31];
  wire [31:0] pc, addr, data, ra;
  wire req, we;
  string hex_file, exp_file;
  integer t = 0, i, done_d = 0;
  wire [31:0] rd = (addr < 32'h8000) ? rom[addr[14:2]] : ram[addr[15:2]];
`ifdef TWO_PORT
  wire [31:0] inst = rom[pc[14:2]];
  wire hold_i = 1'b0;
`else
  wire [31:0] inst = req ? 32'h00000001 : rom[pc[14:2]];
  wire hold_i = req;
`endif
  tinyriscv dut(
    .clk(clk), .rst(rst),
    .rib_ex_req_o(req), .rib_ex_we_o(we), .rib_ex_addr_o(addr),
    .rib_ex_data_i(rd), .rib_ex_data_o(data),
    .rib_pc_addr_o(pc), .rib_pc_data_i(inst),
    .jtag_reg_addr_i(5'd1), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(ra),
    .rib_hold_flag_i(hold_i), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
  );
  initial begin
    if (!$value$plusargs("hex=%s", hex_file)) $fatal(1);
    if (!$value$plusargs("exp=%s", exp_file)) $fatal(1);
    for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
    for (i = 0; i < 16384; i = i + 1) ram[i] = 32'h0;
    $readmemh(hex_file, rom);
    $readmemh(exp_file, expected, 0, 31);
    repeat (6) @(negedge clk);
    rst = 1;
  end
  always @(posedge clk) if (rst) begin
    t = t + 1;
    if (t > 200000) $fatal(1, "TIMEOUT");
    if (req && we && addr >= 32'h20000000 && addr < 32'h20010000) begin
      ram[addr[15:2]] <= data;
      if (addr == 32'h2000F000 && data == 32'h41455399) done_d = 1;
    end
    if (done_d > 0) begin
      done_d = done_d + 1;
      if (done_d == 20) begin
        for (i = 0; i < 32; i = i + 1)
          if (ram[4096 + i] !== expected[i]) $fatal(1, "CIPHER_DIFF i=%0d got=%h exp=%h", i, ram[4096+i], expected[i]);
        $display("ERRANAL_PASS enc_cyc=%0d init_cyc=%0d keyexp_cyc=%0d total_t=%0d", ram[15363], ram[15364], ram[15365], t);
        $finish;
      end
    end
  end
endmodule
"""


def run_cmd(cmd, log_p: pathlib.Path, cwd=None):
    r = sp.run(cmd, cwd=cwd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    log_p.write_text(r.stdout, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"Failed ({r.returncode}): {cmd}\n{r.stdout[-1200:]}")
    return r.stdout


def bin_to_hex(bin_p: pathlib.Path, hex_p: pathlib.Path):
    b = bin_p.read_bytes()
    while len(b) % 4 != 0:
        b += b"\x00"
    words = struct.unpack(f"<{len(b)//4}I", b)
    hex_p.write_text("".join(f"{w:08x}\n" for w in words), encoding="utf-8")
    return len(b)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for fn in ("keys.bin", "sbox.bin"):
        shutil.copy2(AES14 / fn, OUT_DIR / fn)

    # Expected 128 B = 32 words from b1.bin
    b1 = (AES14 / "b1.bin").read_bytes()[:128]
    exp_hex = OUT_DIR / "exp_128b.hex"
    exp_hex.write_text("".join(f"{w:08x}\n" for w in struct.unpack("<32I", b1)), encoding="utf-8")

    # Compile 1-port and 2-port RTL testbenches
    tb_p = OUT_DIR / "tb_simple.sv"
    tb_p.write_text(TB_SIMPLE_SV, encoding="utf-8")
    rtl_files = sorted((RTL_STD / "core").glob("*.v")) + [
        x for x in sorted((RTL_STD / "utils").glob("*.v")) if not x.name.startswith("full_handshake")
    ]
    for mode, extra in [("1port", []), ("2port", ["-DTWO_PORT"])]:
        run_cmd(
            ["iverilog", "-g2012", "-s", "tb", "-I", str(RTL_STD / "core"), "-I", str(RTL_STD / "utils"),
             *extra, "-o", str(OUT_DIR / f"sim_{mode}.vvp"), str(tb_p), *[str(x) for x in rtl_files]],
            OUT_DIR / f"compile_{mode}.log",
        )

    rows = []

    # 1. Unrolled T-table RV32I assembly
    s_p = OUT_DIR / "aes_unrolled.S"
    s_p.write_text(AES_UNROLLED_S, encoding="utf-8")
    run_cmd([PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib",
             "-Wl,-Ttext=0,-e,_start,--no-relax", str(s_p), "-o", str(OUT_DIR / "aes_unrolled.elf")],
            OUT_DIR / "unrolled_gcc.log", cwd=OUT_DIR)
    run_cmd([PREFIX + "objcopy", "-O", "binary", str(OUT_DIR / "aes_unrolled.elf"), str(OUT_DIR / "aes_unrolled.bin")],
            OUT_DIR / "unrolled_obj.log", cwd=OUT_DIR)
    dis_u = run_cmd([PREFIX + "objdump", "-d", "-M", "no-aliases", str(OUT_DIR / "aes_unrolled.elf")],
                    OUT_DIR / "aes_unrolled.dis", cwd=OUT_DIR)
    u_bytes = bin_to_hex(OUT_DIR / "aes_unrolled.bin", OUT_DIR / "aes_unrolled.hex")
    # Count static instructions in block..bne
    m_blk = re.search(r"<block>:(.*?)<park>:", dis_u, re.S)
    u_block_insts = len(re.findall(r"^\s+[0-9a-f]+:\s+[0-9a-f]{8}\s+", m_blk.group(1), re.M)) if m_blk else 0
    for mode in ("1port", "2port"):
        out = run_cmd(["vvp", str(OUT_DIR / f"sim_{mode}.vvp"),
                       f"+hex={(OUT_DIR / 'aes_unrolled.hex').as_posix()}",
                       f"+exp={exp_hex.as_posix()}"],
                      OUT_DIR / f"unrolled_{mode}.log")
        m = re.search(r"ERRANAL_PASS enc_cyc=(\d+) init_cyc=(\d+) keyexp_cyc=(\d+)", out)
        cyc = int(m.group(1))
        rows.append({
            "variant": f"ttable_asm_unrolled_{mode}",
            "port_model": mode,
            "code_bytes": u_bytes,
            "bytes_tested": 128,
            "enc_cycles": cyc,
            "cycles_per_byte": round(cyc / 128.0, 4),
            "vs_paper_24_pct": round((cyc / 128.0 - 24.0) / 24.0 * 100.0, 2),
            "init_cycles": None,
            "keyexp_cycles": None,
            "note": f"Full 10-round FIPS-197 unrolled T-table RV32I (~{u_block_insts} inst/16B block = {u_block_insts/16:.2f} inst/B)",
        })

    # 2. C T-table compiled with -O1, -O2, -O3, -Os
    (OUT_DIR / "crt0.S").write_text(CRT0_S, encoding="utf-8")
    (OUT_DIR / "aes_ttable.c").write_text(AES_TTABLE_C, encoding="utf-8")
    (OUT_DIR / "link.ld").write_text(LINK_LD, encoding="utf-8")
    run_cmd([PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-c", str(OUT_DIR / "crt0.S"), "-o", str(OUT_DIR / "crt0.o")],
            OUT_DIR / "crt0.log")
    for opt in ("O1", "O2", "O3", "Os"):
        run_cmd([PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", f"-{opt}", "-fno-builtin",
                 "-c", str(OUT_DIR / "aes_ttable.c"), "-o", str(OUT_DIR / f"c_{opt}.o")],
                OUT_DIR / f"c_{opt}_cc.log")
        run_cmd([PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-T", str(OUT_DIR / "link.ld"),
                 str(OUT_DIR / "crt0.o"), str(OUT_DIR / f"c_{opt}.o"), "-o", str(OUT_DIR / f"c_{opt}.elf")],
                OUT_DIR / f"c_{opt}_ld.log")
        run_cmd([PREFIX + "objcopy", "-O", "binary", str(OUT_DIR / f"c_{opt}.elf"), str(OUT_DIR / f"c_{opt}.bin")],
                OUT_DIR / f"c_{opt}_oc.log")
        run_cmd([PREFIX + "objdump", "-d", str(OUT_DIR / f"c_{opt}.elf")], OUT_DIR / f"c_{opt}.dis")
        c_bytes = bin_to_hex(OUT_DIR / f"c_{opt}.bin", OUT_DIR / f"c_{opt}.hex")
        for mode in ("1port", "2port"):
            out = run_cmd(["vvp", str(OUT_DIR / f"sim_{mode}.vvp"),
                           f"+hex={(OUT_DIR / f'c_{opt}.hex').as_posix()}",
                           f"+exp={exp_hex.as_posix()}"],
                          OUT_DIR / f"c_{opt}_{mode}.log")
            m = re.search(r"ERRANAL_PASS enc_cyc=(\d+) init_cyc=(\d+) keyexp_cyc=(\d+)", out)
            cyc, init_c, key_c = int(m.group(1)), int(m.group(2)), int(m.group(3))
            rows.append({
                "variant": f"ttable_c_{opt}_{mode}",
                "port_model": mode,
                "code_bytes": c_bytes,
                "bytes_tested": 128,
                "enc_cycles": cyc,
                "cycles_per_byte": round(cyc / 128.0, 4),
                "vs_paper_24_pct": round((cyc / 128.0 - 24.0) / 24.0 * 100.0, 2),
                "init_cycles": init_c,
                "keyexp_cycles": key_c,
                "note": f"GCC -{opt} word-only T-table C; table_init={init_c} cyc, key_expand={key_c} cyc",
            })

    # Append historical byte-level C reference rows from AES14/compiler.csv
    with (AES14 / "compiler.csv").open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cpb = float(r["cycles_per_byte"])
            rows.append({
                "variant": f"byte_sbox_c_{r['version']}_1port",
                "port_model": "1port",
                "code_bytes": int(r["bytes"]),
                "bytes_tested": 128,
                "enc_cycles": int(r["cycles"]),
                "cycles_per_byte": round(cpb, 4),
                "vs_paper_24_pct": round((cpb - 24.0) / 24.0 * 100.0, 2),
                "init_cycles": None,
                "keyexp_cycles": None,
                "note": "Historical AES14/compiler.csv byte-level S-box + xtime C",
            })

    (OUT_DIR / "aes_error_analysis_summary.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    with (OUT_DIR / "aes_error_analysis_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print("=== AES-128 Offline Performance Error Analysis Results ===")
    for r in rows:
        print(f"  {r['variant']:28s} size={r['code_bytes']:5d}B  enc={r['enc_cycles']:6d} cyc  cpb={r['cycles_per_byte']:8.4f}  vs24={r['vs_paper_24_pct']:+7.2f}%  {r['note']}")


if __name__ == "__main__":
    main()
