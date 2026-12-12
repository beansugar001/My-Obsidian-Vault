from pathlib import Path
import hashlib,subprocess,sys,os,csv,math,statistics,json,shutil
archive=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableX_隔离队列与内存重用复现')
work=Path(__file__).resolve().parent
manifest=json.loads((archive/'SHA256校验清单.json').read_text(encoding='utf-8-sig'))
assert all(hashlib.sha256((archive/name).read_bytes()).hexdigest()==value for name,value in manifest.items())
print(len(manifest),'verified')
for size in [64,16]:
    out=work/str(size)
    for group in ['tb','latency','model','revised_rtl','']:
        for source in (archive/group).glob('*'):
            if source.suffix not in ['.v','.py']: continue
            target=out/group/source.name
            target.parent.mkdir(parents=True,exist_ok=True)
            content=source.read_text(encoding='utf-8-sig').replace(r'D:\project\RISCV-63300\_analysis\table_x_quarantine_repro',str(out))
            if size==16:
                content=content.replace("'d64","'d16").replace('halloc(64,','halloc(16,').replace('size: int = 64','size: int = 16')
            target.write_text(content,encoding='utf8')
    env=dict(os.environ, PYTHONUTF8='1',GIT_OPTIONAL_LOCKS='0',GIT_CONFIG_COUNT='1',GIT_CONFIG_KEY_0='safe.directory',GIT_CONFIG_VALUE_0='D:/project/RISCV-63300/三方测试/Repo_Fanglongrui')
    with (out/'run.log').open('wb') as log:
        subprocess.run([sys.executable,'-B','run_table_x_repro.py'],cwd=out,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
    for filename in sorted((out/'data').glob('*')):
        print(size,filename.name,filename.read_bytes()==(archive/'data'/filename.name).read_bytes())
        if 'rev34_sys_handler.csv' in filename.name:
            rows=list(csv.DictReader(filename.open()))
            for stage in ['fill_free_A0_A7','evict_free_A8','reuse_alloc_A0','steady_alloc','steady_free']:
                group=[row for row in rows if row['stage']==stage]
                values=sorted(int(row['cycles']) for row in group)
                print(stage,len(values),statistics.mean(values),values[math.ceil(.99*len(values))-1],max(values),sum(row['valid']=='1' and row['error']=='0' for row in group),len(set(row['addr'] for row in group)))
    for name in ['phase1_orig_rtl_suite','phase3_rev3_clear_df_cache_on_realloc']:
        lines=(out/'logs'/(name+'.log')).read_text().splitlines()
        print([line for line in lines if 'SUMMARY' in line or 'TOTAL' in line])
