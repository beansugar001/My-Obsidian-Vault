import os, sys, glob, json, re, time, struct, subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui'
COMMON = os.path.join(ROOT, 'common')
LOGS = os.path.join(ROOT, 'logs')
BUILD = os.path.join(ROOT, 'build')

GCC_RV = r'D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe'
SIZE_RV = r'D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-size.exe'
OBJDUMP_RV = r'D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objdump.exe'
OBJCOPY_RV = r'D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objcopy.exe'
IVERILOG_BIN = r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin'
IVERILOG = os.path.join(IVERILOG_BIN, 'iverilog.exe')
VVP = os.path.join(IVERILOG_BIN, 'vvp.exe')

SIM_ENV = os.environ.copy()
SIM_ENV['PATH'] = IVERILOG_BIN + os.pathsep + SIM_ENV.get('PATH', '')

os.makedirs(LOGS, exist_ok=True)
for sub in ['s1', 's2', 's3', 's4']:
    os.makedirs(os.path.join(BUILD, sub), exist_ok=True)


def write_log(filename, text):
    p = os.path.join(LOGS, filename)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(text)
    return filename


def bin_to_hex32(bin_path, hex_path):
    data = open(bin_path, 'rb').read()
    pad = (-len(data)) % 4
    if pad:
        data += b'\x00' * pad
    with open(hex_path, 'w', encoding='utf-8') as f:
        for i in range(0, len(data), 4):
            w = struct.unpack_from('<I', data, i)[0]
            f.write(f'{w:08x}\n')


def build_and_host_test(suite_tag, name, src, inc_dirs, extra_cflags, start_o):
    bdir = os.path.join(BUILD, suite_tag)
    rec = {
        'suite': suite_tag, 'name': name, 'src': src,
        'host_compile': 'FAIL', 'host_run': 'FAIL', 'host_out': '',
        'rv_compile': 'FAIL', 'text': 0, 'data': 0, 'bss': 0,
        'flash_ok': False, 'sram_ok': False, 'sb': -1, 'sh': -1,
        'bin_path': '', 'mem_path': '',
        'logs': {}
    }

    # 1. PC Host build & run
    exe = os.path.join(bdir, name + '_host.exe')
    hcmd = ['gcc', '-O2', '-Wall', '-Wextra'] + ['-I' + d for d in inc_dirs] + extra_cflags + [src, '-o', exe]
    hc = subprocess.run(hcmd, capture_output=True, text=True)
    hlog = f'$ {" ".join(hcmd)}\nrc={hc.returncode}\nSTDOUT:\n{hc.stdout}\nSTDERR:\n{hc.stderr}\n'
    if hc.returncode == 0:
        rec['host_compile'] = 'PASS'
        try:
            hr = subprocess.run([exe], capture_output=True, text=True, timeout=10)
            hlog += f'\n$ {exe}\nrc={hr.returncode}\nSTDOUT:\n{hr.stdout}\nSTDERR:\n{hr.stderr}\n'
            rec['host_out'] = hr.stdout.strip()
            rec['host_run'] = 'PASS' if (hr.returncode == 0 and 'status=PASS' in hr.stdout) else 'FAIL'
        except subprocess.TimeoutExpired:
            hlog += '\nTIMEOUT (10s)\n'
            rec['host_run'] = 'TIMEOUT'
    rec['logs']['host'] = write_log(f'{suite_tag}_{name}_host.log', hlog)

    # 2. RV32IM cross-compile, link, size, objcopy, objdump
    obj = os.path.join(bdir, name + '.o')
    elf = os.path.join(bdir, name + '.elf')
    binp = os.path.join(bdir, name + '.bin')
    memp = os.path.join(bdir, name + '.mem')

    rcmd1 = [GCC_RV, '-march=rv32im', '-mabi=ilp32', '-O2', '-ffunction-sections', '-fdata-sections'] + \
            ['-I' + d for d in inc_dirs] + extra_cflags + ['-c', src, '-o', obj]
    r1 = subprocess.run(rcmd1, capture_output=True, text=True)
    rvlog = f'$ {" ".join(rcmd1)}\nrc={r1.returncode}\n{r1.stdout}\n{r1.stderr}\n'

    if r1.returncode == 0:
        rcmd2 = [GCC_RV, '-march=rv32im', '-mabi=ilp32', '-O2', '-nostdlib',
                 '-T', os.path.join(COMMON, 'link_cy63300.lds'),
                 '-Wl,--gc-sections', start_o, obj, '-lgcc', '-o', elf]
        r2 = subprocess.run(rcmd2, capture_output=True, text=True)
        rvlog += f'\n$ {" ".join(rcmd2)}\nrc={r2.returncode}\n{r2.stdout}\n{r2.stderr}\n'
        if r2.returncode == 0:
            rec['rv_compile'] = 'PASS'
            rsz = subprocess.run([SIZE_RV, elf], capture_output=True, text=True)
            rvlog += f'\n$ {SIZE_RV} {elf}\n{rsz.stdout}\n'
            parts = rsz.stdout.strip().splitlines()[-1].split()
            rec['text'] = int(parts[0])
            rec['data'] = int(parts[1])
            rec['bss'] = int(parts[2])
            rec['flash_ok'] = (rec['text'] + rec['data']) <= 65536
            rec['sram_ok'] = (rec['data'] + rec['bss'] + 64) <= 65536

            subprocess.run([OBJCOPY_RV, '-O', 'binary', elf, binp], check=True)
            bin_to_hex32(binp, memp)
            rec['bin_path'] = binp
            rec['mem_path'] = memp

            rdis_o = subprocess.run([OBJDUMP_RV, '-d', obj], capture_output=True, text=True)
            rdis_e = subprocess.run([OBJDUMP_RV, '-d', elf], capture_output=True, text=True)
            rec['sb'] = len(re.findall(r'\tsb\t', rdis_o.stdout))
            rec['sh'] = len(re.findall(r'\tsh\t', rdis_o.stdout))
            rec['elf_sb'] = len(re.findall(r'\tsb\t', rdis_e.stdout))
            rec['elf_sh'] = len(re.findall(r'\tsh\t', rdis_e.stdout))
            rec['logs']['disasm'] = write_log(f'{suite_tag}_{name}_disasm.log', rdis_e.stdout)
            rvlog += f'\nobj sb={rec["sb"]} sh={rec["sh"]} | elf sb={rec["elf_sb"]} sh={rec["elf_sh"]}\n'
    rec['logs']['rv32'] = write_log(f'{suite_tag}_{name}_rv32.log', rvlog)
    return rec


def main():
    summary = {'s1': [], 's2': [], 's3': [], 's4_unit': [], 's4_soc': [], 'git_status': {}}

    # Compile shared start.S
    start_o = os.path.join(BUILD, 'start.o')
    rs = subprocess.run([GCC_RV, '-march=rv32im', '-mabi=ilp32', '-c', os.path.join(COMMON, 'start.S'), '-o', start_o],
                        capture_output=True, text=True)
    write_log('common_start_compile.log', f'rc={rs.returncode}\n{rs.stdout}\n{rs.stderr}\n')
    assert rs.returncode == 0, f'start.S failed: {rs.stderr}'

    # --- S1: 18 MiBench ---
    print('=== [S1] Building & testing 18 MiBench ===')
    s1_dir = os.path.join(ROOT, 's1_mibench')
    for fp in sorted(glob.glob(os.path.join(s1_dir, 'mb_*.c'))):
        name = os.path.splitext(os.path.basename(fp))[0]
        rec = build_and_host_test('s1', name, fp, [COMMON, s1_dir], [], start_o)
        summary['s1'].append(rec)
        print(f'  [S1] {name:20s} host={rec["host_run"]} rv={rec["rv_compile"]} text={rec["text"]} bss={rec["bss"]} sb={rec["sb"]}')

    # --- S2: 9 SPEC ---
    print('=== [S2] Building & testing 9 SPEC ===')
    s2_dir = os.path.join(ROOT, 's2_spec9')
    for fp in sorted(glob.glob(os.path.join(s2_dir, 'sp_*.c'))):
        name = os.path.splitext(os.path.basename(fp))[0]
        rec = build_and_host_test('s2', name, fp, [COMMON, s2_dir], [], start_o)
        summary['s2'].append(rec)
        print(f'  [S2] {name:20s} host={rec["host_run"]} rv={rec["rv_compile"]} text={rec["text"]} bss={rec["bss"]} sb={rec["sb"]}')

    # --- S3: Juliet 10 CWE (base + guard) + Native SEHTAG probe ---
    print('=== [S3] Building & testing Juliet 10 CWE & Native SEHTAG probe ===')
    s3_dir = os.path.join(ROOT, 's3_juliet_cwe')
    s3_specs = [
        ('juliet_cwe10_base',   os.path.join(s3_dir, 'juliet_cwe10.c'),        ['-DSW_GUARD=0']),
        ('juliet_cwe10_guard',  os.path.join(s3_dir, 'juliet_cwe10.c'),        ['-DSW_GUARD=1']),
        ('sehtag_native_probe', os.path.join(s3_dir, 'sehtag_native_probe.c'), []),
    ]
    for name, fp, extra in s3_specs:
        rec = build_and_host_test('s3', name, fp, [COMMON, s3_dir], extra, start_o)
        if name == 'sehtag_native_probe' and rec['bin_path']:
            raw = open(rec['bin_path'], 'rb').read()
            words = [struct.unpack_from('<I', raw, i)[0] for i in range(0, len(raw) - (len(raw) % 4), 4)]
            expected_ops = {
                'WRSPREG_PLBR':  0x0009005F,
                'WRSPREG_BNBSP': 0x0019005F,
                'SETSL_2':       0x002009D5,
                'SETRUST_1':     0x001009DD,
                'WRTAG_1':       0x001009DB,
                'WRTAG_0':       0x000009DB,
                'LDPTR':         0x000909CF,
            }
            op_audit = {}
            audit_txt = '=== Native SEHTAG 32-bit Word Binary Audit ===\n'
            for k, val in expected_ops.items():
                offs = [f'0x{idx*4:04x}' for idx, w in enumerate(words) if w == val]
                op_audit[k] = {'word': f'0x{val:08x}', 'offsets': offs, 'found': len(offs) > 0}
                audit_txt += f'  {k:16s} 0x{val:08x} -> offsets={offs}\n'
            rec['op_audit'] = op_audit
            rec['logs']['op_audit'] = write_log('s3_sehtag_native_opcodes.log', audit_txt)
        summary['s3'].append(rec)
        print(f'  [S3] {name:20s} host={rec["host_run"]} rv={rec["rv_compile"]} text={rec["text"]} bss={rec["bss"]} sb={rec["sb"]}')

    # --- S4: 4 RTL Testbenches ---
    print('=== [S4] Compiling & running 4 RTL testbenches ===')
    s4_dir = os.path.join(ROOT, 's4_rtl_sim')
    rtl_core = os.path.join(REPO, 'rtl', 'core')
    rtl_utils = os.path.join(REPO, 'rtl', 'utils')
    rtl_perips = os.path.join(REPO, 'rtl', 'perips')

    # S4-2, S4-3, S4-4 unit TBs
    unit_tbs = [
        ('tb_new_tcu',      [os.path.join(rtl_core, 'tcu.v')]),
        ('tb_new_bnbcache', [os.path.join(rtl_core, 'bnbcache.v')]),
        ('tb_new_hat_char', [os.path.join(rtl_core, 'mcu_memory_security.v')]),
    ]
    for tb_name, dut_files in unit_tbs:
        tb_v = os.path.join(s4_dir, tb_name + '.v')
        vvp_f = os.path.join(BUILD, 's4', tb_name + '.vvp')
        ccmd = [IVERILOG, '-g2012', '-I', rtl_core, '-I', rtl_utils, '-o', vvp_f] + dut_files + [tb_v]
        cr = subprocess.run(ccmd, capture_output=True, text=True, env=SIM_ENV)
        clog = write_log(f's4_{tb_name}_compile.log', f'$ {" ".join(ccmd)}\nrc={cr.returncode}\n{cr.stdout}\n{cr.stderr}\n')
        urec = {'tb': tb_name, 'compile': 'PASS' if cr.returncode == 0 else 'FAIL', 'sim': 'NOT_RUN', 'logs': {'compile': clog}}
        if cr.returncode == 0:
            t0 = time.time()
            try:
                sr = subprocess.run([VVP, vvp_f], capture_output=True, text=True, env=SIM_ENV, timeout=60)
                dt = time.time() - t0
                slog = write_log(f's4_{tb_name}_sim.log', f'rc={sr.returncode} elapsed={dt:.2f}s\n{sr.stdout}\n{sr.stderr}\n')
                urec['logs']['sim'] = slog
                urec['sim'] = 'DONE'
                urec['elapsed_s'] = round(dt, 2)
                urec['stdout_tail'] = sr.stdout.strip().splitlines()[-3:]
            except subprocess.TimeoutExpired as e:
                dt = time.time() - t0
                so = e.stdout.decode('utf-8', errors='replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
                slog = write_log(f's4_{tb_name}_sim.log', f'TIMEOUT (60s)\n{so}\n')
                urec['logs']['sim'] = slog
                urec['sim'] = 'TIMEOUT'
        summary['s4_unit'].append(urec)
        print(f'  [S4-UNIT] {tb_name:18s} compile={urec["compile"]} sim={urec["sim"]} tail={urec.get("stdout_tail", [])[-1:]}')

    # S4-1: Compile tb_new_soc_runner.v against read-only tinyriscv core
    soc_tb = os.path.join(s4_dir, 'tb_new_soc_runner.v')
    soc_vvp = os.path.join(BUILD, 's4', 'tb_new_soc_runner.vvp')
    core_v_files = [
        os.path.join(rtl_core, f) for f in sorted(os.listdir(rtl_core))
        if f.endswith('.v') and f != 'defines.v'
    ] + [
        os.path.join(rtl_utils, f) for f in sorted(os.listdir(rtl_utils))
        if f.endswith('.v')
    ]
    soc_ccmd = [IVERILOG, '-g2012', '-I', rtl_core, '-I', rtl_utils, '-I', rtl_perips, '-o', soc_vvp] + core_v_files + [soc_tb]
    scr = subprocess.run(soc_ccmd, capture_output=True, text=True, env=SIM_ENV)
    soc_clog = write_log('s4_tb_new_soc_runner_compile.log', f'$ {" ".join(soc_ccmd)}\nrc={scr.returncode}\n{scr.stdout}\n{scr.stderr}\n')
    print(f'  [S4-SOC] compile rc={scr.returncode}')
    if scr.returncode == 0:
        # Run ALL 18 S1 + ALL 9 S2 + ALL 3 S3 through cycle-accurate TinyRISC-V RTL!
        all_progs = summary['s1'] + summary['s2'] + summary['s3']
        for p in all_progs:
            if not p['mem_path']:
                continue
            pname = f'{p["suite"]}_{p["name"]}'
            t0 = time.time()
            srec = {'suite': p['suite'], 'name': p['name'], 'status': 'ERROR', 'pass': 0,
                    'cycles': 0, 'units': 0, 'checksum': '', 'aux0': '', 'sim_total_cyc': 0, 'elapsed_s': 0.0}
            try:
                sr = subprocess.run([VVP, soc_vvp, f'+HEX={p["mem_path"]}', '+MAXCYC=2000000'],
                                    capture_output=True, text=True, env=SIM_ENV, timeout=90)
                dt = time.time() - t0
                srec['elapsed_s'] = round(dt, 2)
                srec['log'] = write_log(f's4_soc_{pname}.log', f'rc={sr.returncode} elapsed={dt:.2f}s\n{sr.stdout}\n{sr.stderr}\n')
                m = re.search(r'RTL_DONE status=(0x[0-9a-fA-F]+) bench_id=(\d+) pass=(\d+) checksum=(0x[0-9a-fA-F]+) cycles=(\d+) units=(\d+) aux0=(0x[0-9a-fA-F]+) sim_total_cyc=(\d+)', sr.stdout)
                if m:
                    srec['status'] = 'PASS' if int(m.group(3)) == 1 else 'FAIL'
                    srec['pass'] = int(m.group(3))
                    srec['checksum'] = m.group(4)
                    srec['cycles'] = int(m.group(5))
                    srec['units'] = int(m.group(6))
                    srec['aux0'] = m.group(7)
                    srec['sim_total_cyc'] = int(m.group(8))
                    if srec['units'] > 0 and srec['cycles'] > 0:
                        srec['cyc_per_unit'] = round(srec['cycles'] / srec['units'], 2)
                        srec['tput_16mhz'] = round(16_000_000.0 / (srec['cycles'] / srec['units']), 2)
                elif 'RTL_TIMEOUT' in sr.stdout:
                    srec['status'] = 'RTL_MAXCYC_TIMEOUT'
                else:
                    srec['status'] = 'NO_DONE_MARKER'
            except subprocess.TimeoutExpired as e:
                dt = time.time() - t0
                srec['elapsed_s'] = round(dt, 2)
                srec['status'] = 'WALL_TIMEOUT_90S'
                so = e.stdout.decode('utf-8', errors='replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
                srec['log'] = write_log(f's4_soc_{pname}.log', f'WALL TIMEOUT (90s)\n{so}\n')
            summary['s4_soc'].append(srec)
            print(f'  [S4-SOC] {pname:26s} {srec["status"]:6s} cyc={srec["cycles"]:8d} units={srec["units"]:5d} cyc/u={srec.get("cyc_per_unit",0):8.2f} ({srec["elapsed_s"]:.2f}s)', flush=True)

    # --- Git read-only proof ---
    gs = subprocess.run(['git', '-C', REPO, 'status', '--porcelain'], capture_output=True, text=True)
    write_log('git_status_readonly_proof.log', f'$ git -C "{REPO}" status --porcelain\nrc={gs.returncode}\nSTDOUT:\n{gs.stdout}\nSTDERR:\n{gs.stderr}\n')
    summary['git_status'] = {'rc': gs.returncode, 'clean': (gs.returncode == 0 and gs.stdout == ''), 'stdout': gs.stdout}

    with open(os.path.join(LOGS, 'run_all_summary.json'), 'w', encoding='utf-8') as jf:
        json.dump(summary, jf, ensure_ascii=False, indent=2)
    print(f'\n=== ALL DONE! Repo clean={summary["git_status"]["clean"]} ===')


if __name__ == '__main__':
    main()
