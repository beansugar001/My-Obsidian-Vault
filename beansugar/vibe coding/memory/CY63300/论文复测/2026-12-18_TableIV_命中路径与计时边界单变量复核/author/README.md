# SEHTAG

Secure and Efficient Hardware-Assisted Tag Architecture for Multidimensional Memory Safety in OS-Less Devices

SEHTAG is a RISC-V hardware extension that enforces memory safety for bare-metal / OS-less devices through a compact 4-bit tag architecture (`{P, T, SL}` = pointer bit, trust bit, 2-bit security level), a Hardware-Assisted Table (HAT) for object bounds and lifecycle states, a MetaCache for parallel metadata validation, and a quarantine-based delayed reuse mechanism. The design is validated by a 55 nm chip tape-out and FPGA synthesis on Xilinx Zynq-7020.

This README covers the **project directory layout**, the **build/run environment**, and **usage** for each component.

## 1. Project Directory

```
.
├── README.md                        This file
├── LICENSE                          MIT License
├── TDSC_SHETAG .pdf                 The accompanying TDSC paper
│
├── rtl/                             Hardware design (Verilog), TinyRISC-V-based SoC
│   ├── core/                        RISC-V core with SEHTAG extensions
│   │   ├── defines.v                Parameters, opcodes, CSR and HAT definitions
│   │   ├── tcu.v                    Tag Computation Unit (pointer/tag propagation rules)
│   │   ├── seu.v                    Security Extension Unit (custom instruction execution)
│   │   ├── bnbcache.v               Base & bound cache (MetaCache) with lifecycle checks
│   │   ├── mcu_security_system.v    Security system top
│   │   ├── mcu_memory_security.v    Memory-security check logic
│   │   ├── memory_security_instruction_handler.v
│   │   ├── ldptr.v / fnld.v / fnst.v / rib.v   Tag-aware load/store & register interfaces
│   │   └── tinyriscv.v / id.v / ex.v / csr_reg.v / ctrl.v / regs.v ...  Base core pipeline
│   ├── debug/                       JTAG debug modules (jtag_top, jtag_dm, uart_debug)
│   ├── perips/                      Peripherals: uart, spi, gpio, timer, ram, rom, plm
│   ├── soc/                         SoC top level (tinyriscv_soc_top.v)
│   ├── tb/                          Testbenches: tcu_tb.v, bnbcache_tb.v, mcu_security_testbench.v, tinyriscv_soc_tb.v, etc.
│   └── utils/                       Common RTL utilities (gen_dff, gen_buf, full_handshake_rx/tx)
│
├── sehtag_experiment_starter/       Experiment firmware (C), run on RTL sim / FPGA
│   ├── Makefile                     Builds every experiment program to .elf + .dis
│   ├── common/                      SEHTAG instruction wrappers & helpers
│   │   ├── sehtag_instr.h           halloc/hfree/LDMeta/setsl/setrust inline wrappers (native / host-emulation / stub)
│   │   ├── perf_counter.h           mcycle/minstret + SEHTAG CSR performance counters
│   │   ├── trap_record.h/.c         Fault expectation & recording (bounds, UAF, double-free, provenance, ...)
│   │   ├── platform.h / platform_stub.c / test_log.h
│   ├── platform/generic/            Bare-metal BSP: crt0.S, trap_entry.S, platform_trap.c, link.ld
│   ├── microbench/instruction_latency.c       Instruction-latency microbenchmarks (hit / miss scenarios)
│   ├── stress/                      Adversarial & capacity stress tests
│   │   ├── metacache_workset.c      MetaCache working-set / capacity sweeps
│   │   ├── hat_exhaustion.c         HAT entry exhaustion
│   │   ├── quarantine_saturation.c  Quarantine queue saturation
│   │   ├── adversarial_alloc.c      Adversarial allocation patterns
│   │   └── wcet_isr.c               WCET of security-check ISR
│   ├── firmware_case/sensor_control.c         Sensor-control case study with attack modes
│   ├── configs/experiment_matrix.csv          Experiment configuration matrix (tag width, HAT/MC sizes, policies, platforms)
│   └── scripts/                     Result parsing & synthesis automation
│       ├── parse_results.py         Aggregate CSV rows -> summary.csv (mean/stdev/p50/p99/hit-rate/...)
│       ├── check_consistency.py     Consistency checks on experimental data
│       ├── count_hdl_loc.sh         HDL line-of-code counting
│       └── vivado_sweep.tcl         Parameterized Vivado synthesis/impl sweep (TAG_WIDTH / HAT_ENTRIES / METACACHE_ENTRIES)
│
└── test/                            RV32IM bare-metal benchmark & vulnerability demo suite
    ├── Makefile / common.mk         Shared RV32IM bare-metal build rules
    ├── main.c / scheme.c/.h         IoT security-scheme demo (TA / device / edge, SM3 + TBF batch verification)
    ├── start.S / trap_entry.S / link.lds / lib/    Startup, trap, and support libraries (uart, xprintf, irq, TRNG, SM3, BF, sbrk, time)
    ├── benchmarks/                  MiBench-style benchmarks (aes, blowfish, crc, sha, gsm, fft, dijkstra, qsort, ...)
    ├── spec_benchmarks/             SPEC CINT2006-style toy kernels (bzip2, mcf, sjeng, astar, hmmer, libquantum, lbm)
    ├── coremark/                    CoreMark benchmark
    ├── vuln_tests/                  Memory-safety vulnerability test cases (see vuln_tests/README.md)
    └── include/                     Public headers
```

## 2. Environment

| Component            | Required tools                                                                   | Notes                                     |
| -------------------- | -------------------------------------------------------------------------------- | ----------------------------------------- |
| Experiment firmware  | RISC-V **RV32IM** bare-metal GCC (`riscv32-unknown-elf-` or `riscv-none-embed-`) | GNU binutils (objdump/size) also required |
| Test suite (`test/`) | `riscv-none-embed-` toolchain (default) or custom via `TOOLDIR` / `PREFIX`       | Bare-metal, no OS                         |
| RTL simulation       | Icarus Verilog / ModelSim / Vivado Simulator                                     | Run the `rtl/tb/*_tb.v` testbenches       |
| FPGA synthesis       | Xilinx Vivado (targets Zynq-7020, e.g. ZEDBOARD-class)                           | `scripts/vivado_sweep.tcl` automation     |
| Result parsing       | Python 3 (stdlib only for `parse_results.py`)                                    | `check_consistency.py` may use extra deps |

Suggested toolchain install (Linux):

```sh
# Example: pull a riscv32 RV32IM toolchain into test/
cd test
wget <riscv32-toolchain-archive> -O riscv-tc.zip   # see test/BUILD_AND_FLASH.md
unzip riscv-tc.zip -d riscv-toolchain/
export PATH="$PWD/riscv-toolchain/bin:$PATH"
```

Check that the compiler is present:

```sh
riscv32-unknown-elf-gcc -v   # or riscv-none-embed-gcc -v
```

## 3. Usage

### 3.1 Experiment firmware (`sehtag_experiment_starter`)

Builds every experiment program into `.elf` + `.dis`:

```sh
cd sehtag_experiment_starter
make CROSS=riscv32-unknown-elf-        # all programs
make list                              # list the built programs
make clean
```

Built programs:

- `microbench/instruction_latency.elf` — checked-load hit/miss latency microbenchmarks
- `stress/metacache_workset.elf`, `stress/hat_exhaustion.elf`, `stress/quarantine_saturation.elf`, `stress/adversarial_alloc.elf`, `stress/wcet_isr.elf`
- `firmware_case/sensor_control.elf` — sensor-control case study with attack modes

The experiments can be parameterized at compile time via `CFLAGS`/`CPPFLAGS`
(e.g. `ITERATIONS`, `MC_ENTRIES`, `BENCH_SCENARIO`) and expect the platform BSP in
`platform/generic/` to be adapted to your SoC (CSR addresses, trap integration).

### 3.2 Test suite (`test/`)

Default demo (IoT security scheme with SM3 + TBF):

```sh
cd test
make                 # firmware.elf / .bin / .hex
make disasm          # firmware.asm / .lst
make size            # memory usage
make clean
```

Benchmarks:

```sh
cd test/benchmarks && make        # bench.elf / .bin / .hex
cd test/spec_benchmarks && make   # spec.elf
cd test/coremark && make          # CoreMark
```

Vulnerability demo (see `test/vuln_tests/README.md`):

```sh
cd test/vuln_tests
make                                # default safe observation mode
make RUN_DESTRUCTIVE=1              # optional destructive probes (lab board only)
make ENABLE_MTVEC_TAMPER=1          # optional mtvec tamper probe
```

All programs print results over UART0 (115200 baud, see `Makefile` for `UART0_*` knobs).
Flash the produced `.bin`/`.hex` image into SoC ROM / on-board flash.

### 3.3 RTL simulation

```sh
# e.g. with Icarus Verilog
cd rtl/tb
iverilog -o sim ../core/*.v ../perips/*.v ../soc/*.v tcu_tb.v   # adapt file list to testbench
vvp sim
```

Key testbenches: `tcu_tb.v` (tag propagation), `bnbcache_tb.v` (base & bound cache),
`mcu_security_testbench.v` (security system), `tinyriscv_soc_tb.v` (SoC).

### 3.4 FPGA synthesis / parameter sweep (Vivado)

```sh
# From a Vivado project named sehtag.xpr
vivado -mode batch -source scripts/vivado_sweep.tcl -tclargs 4 256 8 run_baseline 1
#                                            TAG_WIDTH HAT_ENTRIES MC_ENTRIES RUNNAME SEED
```

The script resets/runs synthesis+implementation, then writes
`results/<RUNNAME>/seed_<SEED>/` with utilization, timing, power and DRC reports.

### 3.5 Result parsing

```sh
python sehtag_experiment_starter/scripts/parse_results.py results.csv --out summary.csv
```
