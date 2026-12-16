from report import *
import shutil
here=P(__file__).resolve().parent
base=P(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测')
progress=base/'CY63300_SEHTAG_论文复测进度表.md'
dest=base/'TableVIII_02_AES加密实物复现'
old=progress.read_bytes()
text=old.decode('utf8')
row,=[l for l in text.splitlines() if l.startswith('| VIII-02 aes enc')]
assert '待上板' in row and not dest.exists()
link=f'[实物报告]({dest.name}/实验报告.md)'
fields=[x.strip() for x in row.split('|')]
if valid:
 status='C · 实物正确，性能差距较大'
 details=f'{link} · AES-128 重建，140 轮，{t:,} 周期，{u:.5f} 周期/B，按 16 MHz 折算 {v:.5f} MB/s'
 gap=f'周期 {u/24-1:+.2%}，吞吐 {v/0.67-1:+.2%}'
 todo='查表部分已需 800 条指令/分组，待核论文实现和硬件加速条件'
else:
 status='D · 已上板，终值未验收'
 details=f'{link} · 旧记录 140 轮，177,910,321 周期，与双核 RTL 外推一致，仅参考 77.56274 周期/B。启动序号加一，完整密文和标记未通过'
 gap='实物差值不可计算'
 todo='双核保留 SRAM 复位复现标记清零。隔离终值与运行记录，确认实物重入触发条件'
summary=f'2 项已上板，严格验收 {int(valid)} 项，16 项待上板'
fields[2:4]=[status,'CY63300 样片 · 按 16 MHz 换算']
fields[5:8]=[details+'。旧 '+fields[5],gap,todo]
new=text.replace(row,'| '+' | '.join(fields[1:-1])+' |').replace('1 项已上板，严格验收 0 项，17 项待上板',summary).replace('表 VIII 的 CRC32 已上板','表 VIII 的 CRC32 和 AES 加密已上板')
nl='\r\n' if '\r\n' in text else '\n'
new=new.replace('## 运行记录'+nl,'## 运行记录'+nl+nl+'- 2026-12-14 · 表 VIII-02 '+details+'。已恢复 V2C，全片及两次运行基线通过。'+nl,1)
assert new.count(link)==2 and P('实验报告.md').is_file() and not list(P('board_runs').rglob('restore_pending.json'))
P('progress_before.md.bak').write_bytes(old)
hashes={p.relative_to(here):sha(p.read_bytes()) for p in sorted(here.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt' and '__pycache__' not in p.parts}
P('SHA256SUMS.txt').write_text(''.join(f'{v}  {k.as_posix()}\n' for k,v in hashes.items()),encoding='utf8')
shutil.copytree(here,dest,ignore=shutil.ignore_patterns('__pycache__'))
assert all(sha((dest/p).read_bytes())==h for p,h in hashes.items())
assert progress.read_bytes()==old
progress.write_bytes(new.encode('utf8'))
assert progress.read_bytes()==new.encode('utf8')
print(dest,len(hashes),summary)
