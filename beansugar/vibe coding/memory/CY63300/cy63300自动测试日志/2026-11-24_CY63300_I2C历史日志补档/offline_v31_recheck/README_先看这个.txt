CY63300 V3.1: original jtag_dm integration + I2C behavioral co-simulation
Date: 2026-11-02

===================================================================
IMPORTANT: this project is a research-level simulation, NOT actual CY63300 silicon RTL.
NO tests in this package can verify that physical CY63300 I2C controller works.
No flash/NVR/OTP operations. Do NOT run this code on the actual chip.
===================================================================

I. WHAT IS REAL SOURCE AND WHAT IS AN ARTIFICIAL MODEL

Actual upstream source preserved:
  rtl/reference/jtag_dm_original.v
  rtl/reference/rib.v
  rtl/reference/ram.v
  rtl/reference/defines.v
  rtl/reference/full_handshake_rx.v
  rtl/reference/full_handshake_tx.v

Original-structure integration experiment:
  rtl/jtag_dm_v31.v
  - Based on jtag_dm.v, retains DMCONTROL/DMSTATUS/Abstract Command paths.
  - Replaces direct, one-cycle SBA write with command valid/ready and response.
  - DMI success reply after synthetic bus acceptance.
  - Still uses original four-phase RX/TX full_handshake modules.
  - Assumes only one outstanding DMI transaction; original DTM RX has no
    complete busy/backpressure handling. Not suitable for fabrication.

Transaction engine:
  rtl/sba_v31_engine.v
  - Derived from V3; whitelist extends to I2C mock register addresses.
  - Still relies on testbench grant/ready/error emulation.
  - Original RIB has no bus-transaction ready/error indication.

I2C behavioral MODEL, NOT actual CY63300 I2C IP:
  rtl/i2c_behavioral_mmio.v
  tb/i2c_slave_bfm.sv
  - I2C base 0x40002800 per CY63300 digital design document, section 4.19.
  - PERI_CLKEN address 0x4002180C and I2c_pclken bit 5.
  - MODULE_CTRL +0x00: I2C enable bit0, TX FIFO enable bit2.
  - TX_FIFO +0x08; CLK_DIV0 +0x10; CLK_DIV1 +0x14;
    I2C_MODE +0x20; I2CM_CTRL +0x28; I2C_STA +0x3c.
  - On this mock, two writes to TX_FIFO represent an address+W byte and one
    payload byte, respectively, which then generate START, 8 addr bits, ACK,
    8 data bits, ACK and STOP. This is a TEST DIALECT; do not assume it matches
    actual CY63300 FIFO sequencing, timing, clock stretching, DMA or IRQ.
  - Open-drain SDA/SCL implemented as driven-low or Hi-Z (pull-up in testbench).
  - A model slave at 7-bit address 0x3c ACKs and records byte.
  - NACK / no-device and stuck-low SDA are emulated.
  - CLK_DIV registers can be written/read, but the mock does NOT implement
    actual SCL divider timing. Clock frequency/hold timing is UNVERIFIED.

Not present: real CY63300 I2C RTL, PADMUX RTL, actual AHB/APB clock/reset bridge,
external OLED module, physical JTAG TAP/DTM, CDC/timing, actual board wiring.

II. RUN UNDER WINDOWS (where you already have Icarus Verilog)

  cd D:\project\RISCV-63300\cy63300_v31_i2c
  powershell -ExecutionPolicy Bypass -File .\run_windows.ps1

Outputs:
  out\compile.txt       Verilog compile diagnostics
  out\v31_results.txt   case results, PASS or FATAL
  out\v31.vcd           signal waveform for GTKWave
  out\v31.vvp           compiled simulation image

Do NOT claim 'PASS' until simulation actually prints V31_ALL_CASES_PASS.
The package was checked for matching modules and begin/end balance, but the
assembler/compiler and waveform tests are not available in this environment.
Upload compile.txt and v31_results.txt even if they contain errors.

III. CASES

CASE A   Original Debug Module Halt/DMSTATUS/AccessRegister retained.
CASE B   SRAM write-read-restore with the ORIGINAL DM handshake modules.
CASE C   CPU arbitration, no early DMI success response.
I2C D   Disabled I2C clock: no SCL/SDA serial activity.
I2C E   Mock I2C enabled: START, address 0x3c ACK, payload ACK, STOP.
I2C F   Slave absent: NACK and STOP, not a false success.
I2C G   SDA held low: detect stuck bus and suppress START.

V3.1 scope = targeted proof of architecture / test harness functionality.
It cannot prove hardware SDA/SCL have pulses, PADMUX is correct, I2C works,
UART debug is off, or an OLED ACKs on the actual CY63300 board.

IV. NEXT AFTER THIS SIMULATION

1. Correct all compilation/runtime assertion failures in the supplied model.
2. Add real CY63300 I2C controller RTL, AHB/APB bridge and PADMUX RTL if available;
   replace behavioral I2C model, then rerun the SAME SDA/SCL tests.
3. Add true bus accepted/complete/error and proper DMI BUSY/backpressure.
4. Only then design an isolated physical I2C test with known pin mux, clock,
   logic analyzer, external pull-ups and independent test master. Avoid flash/NVR.
