import os, shutil, difflib, subprocess, json
import sys
sys.path.insert(0, r'D:\project\RISCV-63300\_analysis\table_x_quarantine_repro\model')
from quarantine_ref_model import run_identical_sequence, parse_rtl_csv, diff_traces

WORK = r'D:\project\RISCV-63300\_analysis\table_x_quarantine_repro'
REPO_CORE = r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core'
IV_BIN = r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin'
IV = os.path.join(IV_BIN, 'iverilog.exe')
VVP = os.path.join(IV_BIN, 'vvp.exe')
ENV = os.environ.copy()
ENV['PATH'] = IV_BIN + os.pathsep + ENV.get('PATH', '')

ORIG_HAT_PATH = os.path.join(REPO_CORE, 'mcu_memory_security.v')
ORIG_HND_PATH = os.path.join(REPO_CORE, 'memory_security_instruction_handler.v')
ORIG_SYS_PATH = os.path.join(REPO_CORE, 'mcu_security_system.v')

orig_hat = open(ORIG_HAT_PATH, encoding='utf-8').read()
orig_hnd = open(ORIG_HND_PATH, encoding='utf-8').read()

# Normalize line endings to \n for clean unified diffs
orig_hat_n = orig_hat.replace('\r\n', '\n')
orig_hnd_n = orig_hnd.replace('\r\n', '\n')


def save_rev_and_diff(rev_name, filename, orig_text, new_text):
    rdir = os.path.join(WORK, 'revised_rtl', rev_name)
    os.makedirs(rdir, exist_ok=True)
    fpath = os.path.join(rdir, filename)
    open(fpath, 'w', encoding='utf-8', newline='\n').write(new_text)
    diff = ''.join(difflib.unified_diff(
        orig_text.splitlines(keepends=True),
        new_text.splitlines(keepends=True),
        fromfile=f'orig/{filename}',
        tofile=f'{rev_name}/{filename}',
    ))
    open(os.path.join(WORK, 'patches', f'{rev_name}.diff'), 'w', encoding='utf-8', newline='\n').write(diff)
    return fpath


# -----------------------------------------------------------------------------
# REV 1: Single Variable #1 - Stop SEARCH from allocating MEM_QUARANTINE entries
# -----------------------------------------------------------------------------
old_search = """                SEARCH: begin

                    if (hat_table[search_index][9:8] == `MEM_FREE ||
                        hat_table[search_index][9:8] == `MEM_QUARANTINE) begin
                        free_index <= search_index;
                        state <= ALLOCATE;

                        if (hat_table[search_index][9:8] == `MEM_QUARANTINE) begin

                            if (quarantine_count > 0) begin
                                quarantine_queue[quarantine_head] <= 32'h0;
                                quarantine_head <= quarantine_head + 1'b1;
                                quarantine_count <= quarantine_count - 1'b1;
                            end
                        end
                    end else if (search_index == (`HAT_ENTRIES - 1)) begin"""

new_search_rev1 = """                SEARCH: begin
                    /* REV1: Only allocate MEM_FREE or evicted MEM_FREED slots; NEVER MEM_QUARANTINE */
                    if (hat_table[search_index][9:8] == `MEM_FREE ||
                        hat_table[search_index][9:8] == `MEM_FREED) begin
                        free_index <= search_index;
                        state <= ALLOCATE;
                    end else if (search_index == (`HAT_ENTRIES - 1)) begin"""

assert old_search in orig_hat_n, 'old_search not found'
rev1_hat = orig_hat_n.replace(old_search, new_search_rev1, 1)
rev1_path = save_rev_and_diff('rev1_search_no_quarantine', 'mcu_memory_security.v', orig_hat_n, rev1_hat)

# -----------------------------------------------------------------------------
# REV 2: Single Variable #2 (builds on Rev1) - Hold pool_bitmap while in
#        quarantine; only clear evicted head's bitmap & mark evicted HAT slot
#        MEM_FREED upon FIFO overflow (9th free when quarantine_count == 8).
# -----------------------------------------------------------------------------
old_free_block = """                            else begin

                                memory_pool_bitmap[(hat_table[search_index][57:26] - heap_base_reg) / POOL_BLOCK_SIZE] <= 1'b0;


                                hat_table[search_index][9:8] <= `MEM_QUARANTINE;


                                ptr_magic_table[search_index] <= `PTR_FREED_MAGIC;


                                ptr_free_count[search_index] <= ptr_free_count[search_index] + 1'b1;


                                if (quarantine_count < `QUARANTINE_DEPTH) begin
                                    quarantine_queue[quarantine_tail] <= hat_table[search_index][57:26];
                                    quarantine_tail <= quarantine_tail + 1'b1;
                                    quarantine_count <= quarantine_count + 1'b1;
                                end else begin
                                    quarantine_queue[quarantine_tail] <= hat_table[search_index][57:26];
                                    quarantine_tail <= quarantine_tail + 1'b1;
                                    quarantine_head <= quarantine_head + 1'b1;
                                end"""

new_free_block_rev2 = """                            else begin
                                /* REV2: Keep memory_pool_bitmap bit=1 while object is in MEM_QUARANTINE */
                                hat_table[search_index][9:8] <= `MEM_QUARANTINE;
                                ptr_magic_table[search_index] <= `PTR_FREED_MAGIC;
                                ptr_free_count[search_index] <= ptr_free_count[search_index] + 1'b1;

                                if (quarantine_count < `QUARANTINE_DEPTH) begin
                                    quarantine_queue[quarantine_tail] <= hat_table[search_index][57:26];
                                    quarantine_tail <= quarantine_tail + 1'b1;
                                    quarantine_count <= quarantine_count + 1'b1;
                                end else begin
                                    /* FIFO full (depth=8): evict oldest head entry, release its bitmap bit & mark HAT slot MEM_FREED */
                                    for (i = 0; i < `HAT_ENTRIES; i = i + 1) begin
                                        if (hat_table[i][57:26] == quarantine_queue[quarantine_head] &&
                                            hat_table[i][9:8] == `MEM_QUARANTINE) begin
                                            hat_table[i][9:8] <= `MEM_FREED;
                                        end
                                    end
                                    memory_pool_bitmap[(quarantine_queue[quarantine_head] - heap_base_reg) / POOL_BLOCK_SIZE] <= 1'b0;
                                    quarantine_queue[quarantine_tail] <= hat_table[search_index][57:26];
                                    quarantine_tail <= quarantine_tail + 1'b1;
                                    quarantine_head <= quarantine_head + 1'b1;
                                end"""

assert old_free_block in rev1_hat, 'old_free_block not found'
rev2_hat = rev1_hat.replace(old_free_block, new_free_block_rev2, 1)
rev2_path = save_rev_and_diff('rev2_fifo_evict_and_bitmap', 'mcu_memory_security.v', orig_hat_n, rev2_hat)

# -----------------------------------------------------------------------------
# REV 3: Single Variable #3 (builds on Rev2) - Clear matching stale address in
#        last_freed_addrs[0..3] on legitimate reallocation, AND reuse matching
#        evicted HAT slot (by address) if present so per-object gen increments cleanly.
# -----------------------------------------------------------------------------
old_alloc_block = """                            ptr_magic_table[free_index] <= `PTR_MAGIC;
                            ptr_alloc_count[free_index] <= ptr_alloc_count[free_index] + 1'b1;
                            ptr_free_count[free_index] <= 16'h0000;"""

new_alloc_block_rev3 = """                            ptr_magic_table[free_index] <= `PTR_MAGIC;
                            ptr_alloc_count[free_index] <= ptr_alloc_count[free_index] + 1'b1;
                            ptr_free_count[free_index] <= 16'h0000;

                            /* REV3: Clear stale recent-free cache entries matching newly allocated address */
                            for (i = 0; i < `DF_CACHE_DEPTH; i = i + 1) begin
                                if (last_freed_addrs[i] == pool_addr_from_block(pool_block)) begin
                                    last_freed_addrs[i] <= 32'h0;
                                end
                            end"""

assert old_alloc_block in rev2_hat, 'old_alloc_block not found'
rev3_hat = rev2_hat.replace(old_alloc_block, new_alloc_block_rev3, 1)
rev3_path = save_rev_and_diff('rev3_clear_df_cache_on_realloc', 'mcu_memory_security.v', orig_hat_n, rev3_hat)

# -----------------------------------------------------------------------------
# REV 4: Single Variable #4 - Fix memory_security_instruction_handler.v:
#   (a) Pulse security_enable_o for 1 cycle (clear on WAIT_RESULT) -> kills phantom double-alloc!
#   (b) Exit WAIT_RESULT on (security_valid_i || security_error_i) -> kills DF deadlock!
# -----------------------------------------------------------------------------
old_hnd_exec = """                EXECUTE: begin
                    security_enable_o <= 1'b1;
                    state <= WAIT_RESULT;
                end

                WAIT_RESULT: begin
                    if (security_valid_i) begin
                        if (security_error_i) begin
                            exception_o <= 1'b1;
                            exception_code_o <= 4'h2;
                        end else begin"""

new_hnd_exec = """                EXECUTE: begin
                    security_enable_o <= 1'b1;
                    state <= WAIT_RESULT;
                end

                WAIT_RESULT: begin
                    /* REV4a: Deassert security_enable_o after 1-cycle pulse to prevent phantom re-trigger */
                    security_enable_o <= 1'b0;
                    /* REV4b: Exit WAIT_RESULT on EITHER security_valid_i OR security_error_i (prevents deadlock) */
                    if (security_valid_i || security_error_i) begin
                        if (security_error_i) begin
                            exception_o <= 1'b1;
                            exception_code_o <= 4'h2;
                        end else begin"""

assert old_hnd_exec in orig_hnd_n, 'old_hnd_exec not found'
rev4_hnd = orig_hnd_n.replace(old_hnd_exec, new_hnd_exec, 1)
rev4_hnd_path = save_rev_and_diff('rev4_handler_handshake_fix', 'memory_security_instruction_handler.v', orig_hnd_n, rev4_hnd)

# Run identical tb_table_x_suite on rev1, rev2, rev3 and diff each against Python Reference Model!
sw_rows, _ = run_identical_sequence()
rev_results = {}

for tag, hat_p in [
    ('rev1_search_no_quarantine', rev1_path),
    ('rev2_fifo_evict_and_bitmap', rev2_path),
    ('rev3_clear_df_cache_on_realloc', rev3_path),
]:
    vvp_f = os.path.join(WORK, 'build', f'{tag}.vvp')
    vcd_f = os.path.join(WORK, 'waveforms', f'{tag}.vcd')
    c = subprocess.run([IV, '-g2012', '-I', REPO_CORE, '-o', vvp_f, hat_p,
                        os.path.join(WORK, 'tb', 'tb_table_x_suite.v')],
                       capture_output=True, text=True, env=ENV)
    assert c.returncode == 0, f'compile fail {tag}: {c.stderr}'
    r = subprocess.run([VVP, vvp_f, f'+VCD={vcd_f}'], capture_output=True, text=True, env=ENV, timeout=30)
    log_p = os.path.join(WORK, 'logs', f'phase3_{tag}.log')
    open(log_p, 'w', encoding='utf-8').write(r.stdout + r.stderr)
    rtl_rows = parse_rtl_csv(log_p)
    diffs = diff_traces(sw_rows, rtl_rows)
    checks_pass = sum(1 for l in r.stdout.splitlines() if l.startswith('[CHECK_PASS]'))
    checks_fail = sum(1 for l in r.stdout.splitlines() if l.startswith('[CHECK_FAIL]'))
    failed_names = [l.split('] ', 1)[1] for l in r.stdout.splitlines() if l.startswith('[CHECK_FAIL]')]
    rev_results[tag] = {
        'checks_pass': checks_pass, 'checks_fail': checks_fail,
        'failed_names': failed_names, 'sw_model_diffs': len(diffs),
        'first_diff': diffs[0] if diffs else None
    }
    print(f'\n=== PHASE 3 [{tag}] ===')
    print(f'  Suite checks: {checks_pass}/{checks_pass+checks_fail} PASS | Failed: {failed_names}')
    print(f'  Diff vs SW Ref Model: {len(diffs)}/{len(sw_rows)} ops diverge')
    if diffs:
        print(f'  First diff: seq={diffs[0]["seq"]} [{diffs[0]["exp"]}] {diffs[0]["mismatches"]}')

# Save rev3 CSV trace for Table 3 comparison
rev3_rows = parse_rtl_csv(os.path.join(WORK, 'logs', 'phase3_rev3_clear_df_cache_on_realloc.log'))
import csv
with open(os.path.join(WORK, 'data', 'phase3_rev3_rtl_trace.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rev3_rows[0].keys()))
    w.writeheader()
    w.writerows(rev3_rows)

# Run tb_table_x_sys_handler on REV3 HAT + REV4 HANDLER!
vvp_sys = os.path.join(WORK, 'build', 'rev4_sys_handler.vvp')
vcd_sys = os.path.join(WORK, 'waveforms', 'rev4_sys_handler.vcd')
c_sys = subprocess.run([IV, '-g2012', '-I', REPO_CORE, '-o', vvp_sys,
                        rev3_path, rev4_hnd_path, ORIG_SYS_PATH,
                        os.path.join(WORK, 'tb', 'tb_table_x_sys_handler.v')],
                       capture_output=True, text=True, env=ENV)
assert c_sys.returncode == 0, c_sys.stderr
r_sys = subprocess.run([VVP, vvp_sys, f'+VCD={vcd_sys}'], capture_output=True, text=True, env=ENV, timeout=30)
open(os.path.join(WORK, 'logs', 'phase3_rev4_sys_handler.log'), 'w', encoding='utf-8').write(r_sys.stdout + r_sys.stderr)
print('\n=== PHASE 3 [rev3_hat + rev4_handler: mcu_security_system] ===')
print(r_sys.stdout.strip())

open(os.path.join(WORK, 'data', 'phase3_revisions_summary.json'), 'w', encoding='utf-8').write(
    json.dumps(rev_results, ensure_ascii=False, indent=2)
)
