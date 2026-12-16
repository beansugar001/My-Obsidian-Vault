from pathlib import Path as P
import sys,shutil,hashlib,json,datetime,re
r=P(sys.argv[1]); root=P(__file__).resolve().parent
run=P('D:/Temp/FFTboard16/fft/board_runs/20261216_185308_291075')
p=r/'CY63300_SEHTAG_论文复测进度表.md'
data=p.read_text(encoding='utf-8-sig')
v=json.loads((root/'verified.json').read_text())
assert (run/'restore/restored_image/readback.bin').read_bytes()==(run/'preflight_flash/readback.bin').read_bytes()
f=r/'TableVIII_第四批_512点FFT_IFFT默认实物_20261216'
f.mkdir(exist_ok=True)
for sub in ['源码与构建','离线验证','样片记录']:(f/sub).mkdir(exist_ok=True)
for name in ['tinyriscv_std','fanglongrui_tag']:
 z=json.loads((root/(name+'.pair.json')).read_text())
 assert z['ok'] and [z['ex'][str(i)]/2 for i in (0,4)]==[q['cycles'] for q in v]
for x in root.iterdir():
 if x.name in ['pair.bin','pair.dis','pair.elf','compare.py']:continue
 if x.suffix in ['.bin','.py','.c','.h','.S','.elf','.dis','.ld','.cmd','.hex'] and x.stat().st_size<2000000:shutil.copy(x,f/'源码与构建')
 if x.suffix in ['.log','.iss','.dump','.json','.csv','.out']:shutil.copy(x,f/'离线验证')
for x in run.rglob('*'):
 if x.is_file() and (x.suffix in ['.json','.log','.tcl'] or x.parent.name=='cold_raw_sba_v2' and x.suffix=='.bin'):
  dest=f/'样片记录'/x.relative_to(run);dest.parent.mkdir(exist_ok=True,parents=True);shutil.copy(x,dest)
s="""# Table VIII 11–12｜512 点 FFT 与 IFFT 默认状态样片
2026-12-16。合并镜像，V3 Q31、Case 4、RV32IM -O2，保持默认配置，无修调。计时只包围单次变换，输入每次从还原后的 SRAM 复制，校验在计时外。旧版 RTL 使用分开编译的函数和高低位读取，本版为同一内核运行时选择方向、低 32 位差分。每次计时不跨越完整计数周期。两套单次 RTL 仅作为移植对照。未采独立墙钟，不能将折算速率写成实测。

|程序|论文周期|旧 RTL|新单轮 RTL|样片平均周期|最小–最大|差值|按 16 MHz 折算 次/秒|
|---|---:|---:|---:|---:|---:|---:|---:|
"""
for x,rtl in zip(v,[93261,105005]):
 s+=f"|{x['name']}|{x['paper']}|{x['prior_rtl']}|{rtl}|{x['cycles']}|{x['minimum']}–{x['maximum']}|{x['percent']:+.3f}%|{x['theoretical_16MHz']:.3f}|\n"
s+="""
## 独立对照与误差边界

单轮版重新编译后，每项比实物少 3 周期。对照 full.dis 与 short.dis 可见全量版在计时窗口内多两次栈写入。直接重编译两轮也会改变机器码，因此另用 loop2.py 仅将全量镜像 0x500、0x760 两处轮次常数从 250 改为 2，保持内核与计时区二进制不变，仅离线运行。两套 RTL 各得 FFT 93,264、IFFT 105,008 周期，逐点输出通过，与实物相同。说明单轮版差异与编译布局有关，不能把 3 周期归因于板卡。该对照也不能解释与论文的全部差距。

实物内核合计 FFT 23,316,000、IFFT 26,252,000 周期。含输入复制、逐轮哈希、记录的组合窗口共 73,137,067 周期，不用于论文单项比较。未测墙钟，未开展易失加速组。结果只评默认状态。

每项 250 次，逐次校验值一致且计时累加与扩展邮箱相符。末轮 512 个复数逐点对照 PC，两项共 8192 B。实物原始记录与双读邮箱见样片记录，逐次周期见离线验证/cycles.csv。论文原始输入、数值格式及编译条件仍未完全核实，不把性能更好直接视为原样复现。主 Flash 已恢复，双备份保留于本机 D:/Temp/FFTboard16/fft/board_runs/，不上传全片。
"""
(f/'实物报告.md').write_text(s,encoding='utf8')
(f/'SHA256.txt').write_text('\n'.join(hashlib.sha256(x.read_bytes()).hexdigest()+'  '+x.relative_to(f).as_posix() for x in sorted(f.rglob('*')) if x.is_file() and x.name!='SHA256.txt'),encoding='utf8')

link=f'[{f.name}实测报告]({f.name}/实物报告.md)'
new=data.replace('样片仍为 10/18，原十项','测频时为 10/18，原十项').replace('实物验收已由 5/18 推进至 10/18（55.56%）','实物验收已由 10/18 推进至 12/18（66.67%）').replace('FFT、IFFT 为周期/次','FFT、IFFT 为周期/次')
new=new.replace('FFT / IFFT · RTL | 待上板','FFT / IFFT · 旧 RTL | 已另测样片').replace('FFT / IFFT 各 250 次已完成，-Os 尚需全量复测 | 仅 RTL','FFT / IFFT 各 250 次已完成，-Os 尚需全量复测 | 默认样片与 RTL')
lines=[]
for i,(x,rtl) in enumerate(zip(v,[93261,105005])):
 k=x['name'];id=11+i
 lines.append(f"| VIII | {k} · 默认样片 | 已实测，评级待复核 | {x['paper']} | {x['cycles']} | {x['percent']:+.3f}%，512 点 × 250，移植版单轮 RTL {rtl}，保留计时区的两轮双 RTL 与样片相同。{link} |")
 pattern=rf'(?m)^\| VIII-{id} .*'
 old=re.search(pattern,new).group()
 new=new.replace(old,f"| VIII-{id} {k} | 样片已验收 · 250 次校验及末轮完整输出通过 | 默认 CY63300 样片 | 512 点 ×250，论文 {x['paper']} 周期/次 | {link} · {x['cycles']} 周期/次，{x['percent']:+.3f}% · "+old.split('|')[5].strip()+' |')
new=new.replace('| VIII | FFT / IFFT · 旧 RTL', '\n'.join(lines)+'\n| VIII | FFT / IFFT · 旧 RTL')
new=new.replace('## 运行记录','## 运行记录\n\n- 2026-12-16 第四批 FFT、IFFT 默认组各 250 次，实物 12/18。'+link+'。未永久修调，V2C 恢复核验通过。')
assert p.read_text(encoding='utf-8-sig')==data and '12/18' in new
(root/'progress_before.md').write_text(data,encoding='utf8')
tmp=p.with_suffix('.fft16.tmp')
with tmp.open('x',encoding='utf8') as g:g.write(new)
tmp.replace(p)
assert p.read_text(encoding='utf8')==new
print(f)

