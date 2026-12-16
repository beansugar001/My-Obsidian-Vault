from pathlib import Path as P
import shutil,hashlib,re,json,os
here=P(__file__).resolve().parent
os.chdir(here)
base=P(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测')
progress=base/'CY63300_SEHTAG_论文复测进度表.md'
dest=base/'TableVIII_01_CRC32实物复现'
old=progress.read_bytes()
text=old.decode('utf8')
row,=[l for l in text.splitlines() if l.startswith('| VIII-01 crc32')]
assert '待上板' in row and not dest.exists()
a,b=[json.loads(p.read_bytes()) for p in sorted(P('board_runs').glob('*/audit.json'))]
assert a['baseline'] and b['baseline'] and not a['valid'] and not list(P('board_runs').rglob('restore_pending.json'))
link=f'[实物报告]({dest.name}/实验报告.md)'
fields=[x.strip() for x in row.split('|')]
if b['valid']:
 u=b['cycles']/8192000
 v=16/u
 status='已实测 · 重建实现'
 summary=f'1 项有有效芯片结果（CRC32 重建），17 项待上板'
 details=f'{link} · {b["cycles"]:,} 周期，{u:.5f} 周期/B，按 16 MHz 折算 {v:.5f} MB/s'
 gap=f'{u-8:+.5f} 周期/B（{u/8-1:+.2%}），吞吐 {v/2-1:+.2%}'
 todo='两次冷启动，一次有效。原始输入、实现和计时范围待核'
elif (here/'reference_only.json').is_file():
 u=json.loads(P('reference_only.json').read_text())['cycles_per_byte']
 status='已上板 · 完成标记未通过'
 summary='1 项已上板，严格验收 0 项，17 项待上板'
 details=f'{link} · 第二轮 CRC 正确，完成字为零。仅参考 {u:.5f} 周期/B，按 16 MHz 折算 {16/u:.5f} MB/s'
 gap=f'参考 {u/8-1:+.2%} 周期/B，吞吐 {8/u-1:+.2%}'
 todo='两次冷启动，严格验收 0/2。补启动序号和分段进度'
else:
 status='已上板 · 未取得有效终值'
 summary='1 项已上板但无有效终值，17 项待上板'
 details=f'{link} · 两轮未通过终值检查'
 gap='实物差值不可计算'
 todo='分段记录建表、填充与轮数进度，定位未完成阶段'
fields[2:4]=[status,'CY63300 样片 · 按 16 MHz 换算']
fields[5:8]=[details+'。旧 '+fields[5],gap,todo]
new=text.replace(row,'| '+' | '.join(fields[1:-1])+' |').replace('表 VIII 已有 18 项 RTL 预跑，归档中找到的对应芯片结果为 0 项。','表 VIII 已有 18 项 RTL 预跑，'+summary+'。').replace('表 VIII 现值均来自缩小或改写的单轮 RTL 测试。','表 VIII 的 CRC32 已上板，其余现值来自缩小或改写的单轮 RTL 测试。').replace('更新于 2026-12-13 ·','更新于 2026-12-14 ·',1)
nl='\r\n' if '\r\n' in text else '\n'
new=new.replace('## 运行记录'+nl,'## 运行记录'+nl+nl+'- 2026-12-14 · 表 VIII-01 '+details+'。两轮均已恢复 V2C，通过 64 KiB 比对与运行检查。'+nl,1)
assert new.count(link)==2 and P('实验报告.md').is_file()
P('progress_before.md.bak').write_bytes(old)
hashes={p.relative_to(here):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(here.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt'}
P('SHA256SUMS.txt').write_text(''.join(f'{v}  {k.as_posix()}\n' for k,v in hashes.items()),encoding='utf8')
shutil.copytree(here,dest)
assert all(hashlib.sha256((dest/p).read_bytes()).hexdigest()==h for p,h in hashes.items())
assert progress.read_bytes()==old
progress.write_bytes(new.encode('utf8'))
assert progress.read_bytes()==new.encode('utf8')
print(dest,len(hashes),summary)
