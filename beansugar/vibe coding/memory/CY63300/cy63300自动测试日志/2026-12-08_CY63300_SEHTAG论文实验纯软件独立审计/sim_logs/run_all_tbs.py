import os, shutil, subprocess, time, glob, re

repo = r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui'
rtl = os.path.join(repo, 'rtl')
tb_dir = os.path.join(rtl, 'tb')
out_dir = r'D:\project\RISCV-63300\_analysis\codex_paper_audit\m6_tb'
cwd_dir = os.path.join(out_dir, 'run_cwd')
os.makedirs(cwd_dir, exist_ok=True)

# Copy instdata.txt into cwd_dir so any relative read works without touching Repo_Fanglongrui
inst_src = os.path.join(tb_dir, 'instdata.txt')
if os.path.exists(inst_src):
    shutil.copy2(inst_src, os.path.join(cwd_dir, 'instdata.txt'))

iverilog_bin = r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin'
iverilog = os.path.join(iverilog_bin, 'iverilog.exe')
vvp = os.path.join(iverilog_bin, 'vvp.exe')

env = os.environ.copy()
env['PATH'] = iverilog_bin + os.pathsep + env.get('PATH', '')

inc_dirs = [
    os.path.join(rtl, 'core'),
    os.path.join(rtl, 'utils'),
    os.path.join(rtl, 'perips'),
    os.path.join(rtl, 'debug'),
    os.path.join(rtl, 'soc'),
]

# Also collect all non-defines RTL .v files for fallback if -y misses a filename!=module_name file
all_rtl_v = []
for d in inc_dirs:
    for f in sorted(os.listdir(d)):
        if f.endswith('.v') and f != 'defines.v':
            all_rtl_v.append(os.path.join(d, f))

# Check $readmemh/$readmemb paths across rtl/
print('=== $readmem references in rtl/ ===')
for root, _, files in os.walk(rtl):
    for f in sorted(files):
        if f.endswith('.v'):
            fp = os.path.join(root, f)
            with open(fp, 'r', encoding='utf-8', errors='replace') as fh:
                for idx, line in enumerate(fh, 1):
                    if 'readmem' in line:
                        print(f'  {os.path.relpath(fp, rtl)}:{idx}: {line.strip()}')

tbs = sorted(f for f in os.listdir(tb_dir) if f.endswith('.v'))
print(f'\n=== Running {len(tbs)} testbenches ===')

summary = []
for tb in tbs:
    tb_path = os.path.join(tb_dir, tb)
    base = os.path.splitext(tb)[0]
    vvp_out = os.path.join(out_dir, base + '.vvp')
    if os.path.exists(vvp_out):
        os.remove(vvp_out)

    # First try with -y library dirs (clean, avoids unrelated module syntax issues)
    cmd = [iverilog, '-g2012', '-o', vvp_out]
    for d in inc_dirs:
        cmd += ['-I', d, '-y', d]
    cmd.append(tb_path)

    c_res = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=cwd_dir)
    mode = '-y'
    if c_res.returncode != 0 and ('Unknown module type' in c_res.stderr or 'Unable to bind' in c_res.stderr):
        # Retry with all RTL files explicitly passed
        cmd2 = [iverilog, '-g2012', '-o', vvp_out]
        for d in inc_dirs:
            cmd2 += ['-I', d]
        cmd2 += all_rtl_v + [tb_path]
        c_res2 = subprocess.run(cmd2, capture_output=True, text=True, env=env, cwd=cwd_dir)
        if c_res2.returncode == 0 or len(c_res2.stderr) < len(c_res.stderr):
            c_res = c_res2
            mode = 'all_rtl'

    log_path = os.path.join(out_dir, base + '.log')
    with open(log_path, 'w', encoding='utf-8') as lf:
        lf.write(f'=== COMPILE ({mode}) rc={c_res.returncode} ===\n')
        lf.write(c_res.stdout + '\n' + c_res.stderr + '\n')

    if c_res.returncode != 0:
        err_preview = ' | '.join(l.strip() for l in c_res.stderr.splitlines()[:5])
        print(f'[COMPILE FAIL] {tb} ({mode}): {err_preview}')
        summary.append((tb, 'COMPILE_FAIL', err_preview, ''))
        continue

    t0 = time.time()
    try:
        r_res = subprocess.run([vvp, vvp_out], capture_output=True, text=True, env=env, cwd=cwd_dir, timeout=20)
        dt = time.time() - t0
        status = f'RUN_OK (rc={r_res.returncode}, {dt:.2f}s)'
        out_txt = r_res.stdout + ('\n[STDERR]\n' + r_res.stderr if r_res.stderr else '')
    except subprocess.TimeoutExpired as e:
        dt = time.time() - t0
        status = f'TIMEOUT_20S ({dt:.2f}s)'
        so = e.stdout.decode('utf-8', errors='replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
        se = e.stderr.decode('utf-8', errors='replace') if isinstance(e.stderr, bytes) else (e.stderr or '')
        out_txt = so + ('\n[STDERR]\n' + se if se else '')

    with open(log_path, 'a', encoding='utf-8') as lf:
        lf.write(f'\n=== SIM {status} ===\n')
        lf.write(out_txt + '\n')

    lines = [l for l in out_txt.splitlines() if l.strip()]
    print(f'[{status}] {tb} ({mode}) -> {len(lines)} lines')
    for l in lines[:8]:
        print('    ', l[:140])
    if len(lines) > 12:
        print(f'    ... ({len(lines) - 12} lines omitted) ...')
        for l in lines[-4:]:
            print('    ', l[:140])
    elif len(lines) > 8:
        for l in lines[8:]:
            print('    ', l[:140])
    summary.append((tb, status, c_res.stderr.strip()[:120], f'{len(lines)} lines'))
