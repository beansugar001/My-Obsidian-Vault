from pathlib import Path
import hashlib,json,shutil,pypdf,re
x=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableX_隔离队列与内存重用复现')
b=x/'独立复核/16'
r=Path(r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui')
w=Path('X2')
dirs='论文原文与实验要求核对 历史实验复核 原始RTL实验 软件参考模型 修订版RTL实验 UAF与代际检查 边界与压力测试 周期延迟统计 单变量对照实验 误差原因分析 独立复核 最终实验报告 一键复测脚本与使用说明'.split()
d=[w]+[w/f'{i:02}_{s}' for i,s in enumerate(dirs,1)]
for p in d:p.mkdir(exist_ok=True)
def put(p,s):p.write_text(s,encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
pdf=Path(r'D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf')
for i,page in enumerate(pypdf.PdfReader(pdf).pages,1):
 put(d[1]/f'p{i}.txt',page.extract_text())
m=json.loads((x/'SHA256校验清单.json').read_text('utf-8-sig'))
old=Path(r'D:\project\RISCV-63300\_analysis\table_x_quarantine_repro')
print(len(m),sum(sha(x/k)==v for k,v in m.items()),sum((old/k).exists() and sha(old/k)==v for k,v in m.items()))
for p in [x,b,old,x.parent.parent/'cy63300自动测试日志',r/'rtl/core']:
 a=[]
 for f in p.rglob('*'):
  if f.is_file() and f.suffix in '.v .py .txt .md .log .vcd .csv .json'.split():
   a.append(sha(f)+' '+str(f.relative_to(p)))
   if f.suffix=='.md':
    lines=f.read_text('utf8','replace').splitlines()
    for line in lines:
     if re.search('隔离队列|GEN_MISMATCH|Table X\\b',line,re.I):a.append(line[:300])
 put(d[2]/(p.name+'.txt'),'\n'.join(a))
for f in [*x.glob('*.md'),*x.glob('*.json'),*b.parent.glob('*.txt'),*b.parent.glob('复核*.md'),b/'run.log',b/'run_table_x_repro.py']:shutil.copy(f,d[2])
for q in ['tb','model','revised_rtl','patches','latency','logs','data','waveforms']:shutil.copytree(b/q,d[2]/q,dirs_exist_ok=True)
shutil.copytree(r/'rtl/core',d[3]/'core',dirs_exist_ok=True)
put(d[1]/'原文哈希.txt',sha(pdf)+' '+str(pdf))
shutil.copy(__file__,d[2])
