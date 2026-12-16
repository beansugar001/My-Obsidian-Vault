# Additional evidence (role B)

## Environment / preflight

- The first `python team.py check` run on 2026-12-15 stopped at `vivado -version`: Vivado 2025.2 prints the version but returns exit code 1, and `team.py` uses `check=True`. The failure transcript is saved as `out/extra/preflight_check.txt`.
- A PATH wrapper (`vivado_2025_2_version_wrapper.txt`) now normalizes only that informational `-version` exit status to 0; real batch invocations are forwarded unchanged. `python team.py check` was rerun on 2026-12-16 and exited 0, running the quick MC regression and printing `PREVIEW READY`; the successful transcript is `check_console_20261216.log`. `team.py`, the device and the constraints were not modified.
- Vivado 2022.2 was not installed; the available installation is `D:/Vivado/2025.2`. The task/user confirmed 2022.2 is not required, so the FPGA results are delivered as a separately labeled 2025.2 column. Icarus was installed at `C:/iverilog` (version 12.0). Python is 3.14.7 (the package recommends 3.10; standard-library-only scripts were not run with `-O`). GCC is 16.2.0.

## Targeted shifter equivalence test

- `shift_tb.v` instantiates `ex` directly and checks 4000 deterministic random cases covering SLL, SLLI, SRL, SRLI, SRA and SRAI. R-type SLL deliberately drives `op1_i` independently of `reg1_rdata_i`, so the shared left-shift input mux is exercised.
- Candidate and unmodified `v7_xil/ex.v` were compiled separately with `iverilog -g2012` and simulated. Both report `vectors=4000 mismatches=0 hash=af822b4c` and `SHIFT_TB PASS`.
- Logs: `shift_candidate.log`, `shift_base.log`; compile logs are alongside them.

## Pre-existing combinational loop and timing caveat

- `check_timing` in every V7-family run reports one combinational loop (four with `-flatten_hierarchy full`). DRC reports the corresponding `LUTLP-1` Critical Warning. The supplied 2022.2 V7 report has the same one loop; `base_clean` has none.
- Because `report_timing_summary` breaks the loop, a separate direct `report_timing` was run against the routed reference checkpoint. For the loop-affected endpoint `u_id_ex/reg2_rdata_ff/qout_reg[7]/D`, the direct 100 MHz slack is -10.959 ns, versus the summary WNS of -4.466 ns. This is recorded in `ref_unreported_loop_path.rpt`; the direct candidate HAT-loop path is -1.841 ns (`candidate_loop_path_from_hat.rpt`). All path numbers remain negative, so no timing-closure claim is made.
- At 50 MHz, the power-flow `timing50.rpt` gives WNS -0.959 ns for ref/share and +6.262 ns for candidate. These results come from overriding the clock on the existing routed checkpoints and are not independent 50 MHz implementations or timing signoff. The 100 MHz summary WNS remains negative for every implementation.

## Power measurements

- `power_summary.txt` contains the 50 MHz SAIF and 100 MHz default-activity values parsed from the generated reports. Reference/share/candidate all have 74% net annotation (High confidence) in the SAIF runs. A board-level or silicon power measurement was not performed; such measurements are explicitly outside this task.
- Default 100 MHz activity reports have no SAIF, Medium confidence, and no matched-net field. The 50 MHz numbers are only for same-clock local comparison.

