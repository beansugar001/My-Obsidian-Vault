"""One-click reproducible master runner for SEHTAG Paper Table X reproduction (Phases 1-4)."""
import os, sys, csv, json, hashlib, subprocess

WORK = os.path.dirname(os.path.abspath(__file__))
REPO = r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui'
REPO_CORE = os.path.join(REPO, 'rtl', 'core')
IV_BIN = r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin'
IV = os.path.join(IV_BIN, 'iverilog.exe')
VVP = os.path.join(IV_BIN, 'vvp.exe')
ENV = os.environ.copy()
ENV['PATH'] = IV_BIN + os.pathsep + ENV.get('PATH', '')


def format_q_order(raw_str, q_head, q_count):
    raw = raw_str.split('|')
    out = []
    for k in range(q_count):
        v = int(raw[(q_head + k) % 8], 16)
        if v >= 0x20000000:
            out.append(f'A{(v - 0x20000000) // 0x100}')
        else:
            out.append('0x0')
    return '[' + ', '.join(out) + ']'


def main():
    for d in ['logs', 'waveforms', 'build', 'data', 'patches']:
        os.makedirs(os.path.join(WORK, d), exist_ok=True)

    # Toolchain versions
    iv_ver = subprocess.run([IV, '-V'], capture_output=True, text=True, env=ENV).stdout
    py_ver = subprocess.run([sys.executable, '--version'], capture_output=True, text=True).stdout
    open(os.path.join(WORK, 'logs', 'toolchain_versions.log'), 'w', encoding='utf-8').write(
        f'Python: {py_ver}\nIcarus Verilog:\n{iv_ver}\n'
    )

    # Phase 1a: Original RTL suite
    vvp1 = os.path.join(WORK, 'build', 'orig_suite.vvp')
    vcd1 = os.path.join(WORK, 'waveforms', 'orig_rtl_suite.vcd')
    subprocess.run([IV, '-g2012', '-I', REPO_CORE, '-o', vvp1,
                    os.path.join(REPO_CORE, 'mcu_memory_security.v'),
                    os.path.join(WORK, 'tb', 'tb_table_x_suite.v')], check=True, env=ENV)
    r1 = subprocess.run([VVP, vvp1, f'+VCD={vcd1}'], capture_output=True, text=True, env=ENV, timeout=30)
    open(os.path.join(WORK, 'logs', 'phase1_orig_rtl_suite.log'), 'w', encoding='utf-8').write(r1.stdout + r1.stderr)

    # Phase 1b: Original Sys Handler
    vvp2 = os.path.join(WORK, 'build', 'orig_sys.vvp')
    vcd2 = os.path.join(WORK, 'waveforms', 'orig_sys_handler.vcd')
    subprocess.run([IV, '-g2012', '-I', REPO_CORE, '-o', vvp2,
                    os.path.join(REPO_CORE, 'mcu_memory_security.v'),
                    os.path.join(REPO_CORE, 'memory_security_instruction_handler.v'),
                    os.path.join(REPO_CORE, 'mcu_security_system.v'),
                    os.path.join(WORK, 'tb', 'tb_table_x_sys_handler.v')], check=True, env=ENV)
    r2 = subprocess.run([VVP, vvp2, f'+VCD={vcd2}'], capture_output=True, text=True, env=ENV, timeout=30)
    open(os.path.join(WORK, 'logs', 'phase1_orig_sys_handler.log'), 'w', encoding='utf-8').write(r2.stdout + r2.stderr)

    # Phase 2: Python Reference Model & Diff
    subprocess.run([sys.executable, '-B', os.path.join(WORK, 'model', 'quarantine_ref_model.py')], check=True)

    # Phase 3: Single-variable RTL revisions
    subprocess.run([sys.executable, '-B', os.path.join(WORK, 'revised_rtl', 'run_phase3_revisions.py')], check=True)

    # Phase 4: Cycle latency benchmarks
    subprocess.run([sys.executable, '-B', os.path.join(WORK, 'latency', 'run_phase4_latency.py')], check=True)

    # Print Table 3 (EXP4+EXP5 full sequence) for both ORIG and REV3
    for label, fn in [('ORIG_RTL', 'phase1_orig_rtl_trace.csv'), ('REV3_RTL', 'phase3_rev3_rtl_trace.csv')]:
        print(f'\n=== TABLE3_EXTRACT: {label} ===')
        rows = list(csv.DictReader(open(os.path.join(WORK, 'data', fn), encoding='utf-8')))
        for r in rows:
            if r['exp'] in ('EXP4_SETUP', 'EXP4_FILL8', 'EXP4_EVICT_A8', 'EXP5_REUSE', 'EXP5_VAL_NEW'):
                qh, qc = int(r['q_head']), int(r['q_count'])
                q_str = format_q_order(r['q_raw_0_7'], qh, qc)
                print(f"  seq={r['seq']:>2s} | {r['op']:8s} | {r['addr']} | qc={qc} h={qh} t={r['q_tail']} | {q_str:34s} | st={r['obj_state']} | gen={r['obj_gen']} | bm={r['pool_bitmap']} | ok={r['valid']} ec={r['err_code']} | cyc={r['cycles']}")

    # Git status read-only proof
    gs = subprocess.run(['git', '-C', REPO, 'status', '--porcelain'], capture_output=True, text=True)
    open(os.path.join(WORK, 'logs', 'git_status_readonly_proof.log'), 'w', encoding='utf-8').write(
        f'$ git -C "{REPO}" status --porcelain\nrc={gs.returncode}\nSTDOUT:\n{gs.stdout}\nSTDERR:\n{gs.stderr}\n'
    )
    print(f'\n=== GIT_CLEAN={gs.returncode == 0 and gs.stdout == ""} ===')


if __name__ == '__main__':
    main()
