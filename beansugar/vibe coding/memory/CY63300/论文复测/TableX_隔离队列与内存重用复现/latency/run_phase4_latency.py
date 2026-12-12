import os, subprocess, statistics, json, csv

WORK = r'D:\project\RISCV-63300\_analysis\table_x_quarantine_repro'
REPO_CORE = r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core'
IV_BIN = r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin'
IV = os.path.join(IV_BIN, 'iverilog.exe')
VVP = os.path.join(IV_BIN, 'vvp.exe')
ENV = os.environ.copy()
ENV['PATH'] = IV_BIN + os.pathsep + ENV.get('PATH', '')

ORIG_HAT = os.path.join(REPO_CORE, 'mcu_memory_security.v')
ORIG_HND = os.path.join(REPO_CORE, 'memory_security_instruction_handler.v')
ORIG_SYS = os.path.join(REPO_CORE, 'mcu_security_system.v')
REV3_HAT = os.path.join(WORK, 'revised_rtl', 'rev3_clear_df_cache_on_realloc', 'mcu_memory_security.v')
REV4_HND = os.path.join(WORK, 'revised_rtl', 'rev4_handler_handshake_fix', 'memory_security_instruction_handler.v')

configs = [
    ('orig_standalone', [ORIG_HAT, os.path.join(WORK, 'latency', 'tb_table_x_latency_mod.v')]),
    ('rev3_standalone', [REV3_HAT, os.path.join(WORK, 'latency', 'tb_table_x_latency_mod.v')]),
    ('orig_sys_handler', [ORIG_HAT, ORIG_HND, ORIG_SYS, os.path.join(WORK, 'latency', 'tb_table_x_latency_sys.v')]),
    ('rev34_sys_handler', [REV3_HAT, REV4_HND, ORIG_SYS, os.path.join(WORK, 'latency', 'tb_table_x_latency_sys.v')]),
]

all_stats = {}

for cname, srcs in configs:
    vvp_f = os.path.join(WORK, 'build', f'lat_{cname}.vvp')
    c = subprocess.run([IV, '-g2012', '-I', REPO_CORE, '-o', vvp_f] + srcs, capture_output=True, text=True, env=ENV)
    assert c.returncode == 0, f'compile fail {cname}: {c.stderr}'
    r = subprocess.run([VVP, vvp_f], capture_output=True, text=True, env=ENV, timeout=60)
    log_p = os.path.join(WORK, 'logs', f'phase4_lat_{cname}.log')
    open(log_p, 'w', encoding='utf-8').write(r.stdout + r.stderr)

    # Parse LAT lines
    by_stage = {}
    raw_rows = []
    for line in r.stdout.splitlines():
        if line.startswith('LAT,'):
            _, stage, idx, cyc, val, err, ec, addr = line.split(',')
            rec = {'stage': stage, 'idx': int(idx), 'cycles': int(cyc),
                   'valid': int(val), 'error': int(err), 'err_code': ec, 'addr': addr}
            raw_rows.append(rec)
            by_stage.setdefault(stage, []).append(rec)

    csv_p = os.path.join(WORK, 'data', f'phase4_lat_{cname}.csv')
    with open(csv_p, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['stage', 'idx', 'cycles', 'valid', 'error', 'err_code', 'addr'])
        w.writeheader()
        w.writerows(raw_rows)

    st_summary = {}
    print(f'\n=== PHASE 4 LATENCY [{cname}] ===')
    for stage in ['init_alloc', 'fill_free_A0_A7', 'evict_free_A8', 'reuse_alloc_A0', 'steady_alloc', 'steady_free']:
        recs = by_stage.get(stage, [])
        valid_recs = [x for x in recs if x['valid'] == 1 and x['error'] == 0]
        err_recs = [x for x in recs if x['error'] == 1]
        cycs_all = [x['cycles'] for x in recs]
        cycs_ok = [x['cycles'] for x in valid_recs]
        use_c = cycs_ok if cycs_ok else cycs_all
        mean_v = round(statistics.mean(use_c), 3) if use_c else 0.0
        med_v = round(statistics.median(use_c), 3) if use_c else 0.0
        min_v = min(use_c) if use_c else 0
        max_v = max(use_c) if use_c else 0
        std_v = round(statistics.pstdev(use_c), 3) if len(use_c) > 1 else 0.0
        st_summary[stage] = {
            'total_n': len(recs), 'valid_n': len(valid_recs), 'err_n': len(err_recs),
            'mean': mean_v, 'median': med_v, 'min': min_v, 'max': max_v, 'std': std_v,
            'sample_err_codes': sorted(set(x['err_code'] for x in err_recs))
        }
        print(f'  {stage:16s} | N_ok={len(valid_recs):3d}/{len(recs):3d} (err={len(err_recs):3d}) | mean={mean_v:6.2f} med={med_v:5.1f} min={min_v:3d} max={max_v:3d} std={std_v:5.2f} {st_summary[stage]["sample_err_codes"]}')
    all_stats[cname] = st_summary

open(os.path.join(WORK, 'data', 'phase4_latency_summary.json'), 'w', encoding='utf-8').write(
    json.dumps(all_stats, ensure_ascii=False, indent=2)
)
