from pathlib import Path as P
import hashlib,shutil
o=P(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测')
n='2026-12-18_TableIV_D6_作者设置与独立事件复测'
p=o/'CY63300_SEHTAG_论文复测进度表.md'
old=p.read_bytes()
t=shutil.copytree(n,o/n)
for line in (t/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines():
 h,f=line.split('  ',1)
 assert hashlib.sha256((t/f).read_bytes()).hexdigest()==h
(t/'02_制包验收/进度表更新前.md.bak').write_bytes(old)
i=old.index(b'\n')+1
s=f"""
## 2026-12-18｜Table IV D6 作者设置复测包（正式1440轮待回传）
- [最新任务包]({n}/01_发给同学/TIV_D6.zip) · [验收记录与限制]({n}/00_验收记录与边界.md)。D5保留。XSim与Icarus各72组缩规模和3个253存活诊断；XSim十万次读命中单轮C净周期6.00076、停顿0。未上板，评级不变。
- 独立BASE链表及防护服务窗口只作代理；新建、非满释放为子样本，245存活+8隔离与253存活分列。第5、10行按原任务书只复核旧日志，未作为D6正式成绩。
""".encode()
assert old==p.read_bytes()
p.write_bytes(old[:i]+s+old[i:])
assert p.read_bytes().replace(s,b'',1)==old
print(t,len(list(t.rglob('*'))))

