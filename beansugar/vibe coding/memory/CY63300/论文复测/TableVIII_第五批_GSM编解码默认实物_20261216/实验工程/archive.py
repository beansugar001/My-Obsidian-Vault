from pathlib import Path as P
import shutil,sys,json,hashlib,re
b=P(__file__).resolve().parent
r=P(sys.argv[1]);run=P('D:/Temp/GSM16/gsm/board_runs')/sys.argv[2]
v=json.loads((b/'verified.json').read_text())
p=r/'CY63300_SEHTAG_论文复测进度表.md'
s=p.read_text(encoding='utf-8-sig')
out=r/'TableVIII_第五批_GSM编解码默认实物_20261216'
out.mkdir(exist_ok=True)
def copy(x,f):
 f.parent.mkdir(parents=True,exist_ok=True)
 shutil.copy2(x,f)
for x in b.rglob('*'):
 if not x.is_file() or x.suffix in ['.pyc','.exe','.vvp','.o'] or x.name=='progress_before.md':continue
 a=x.relative_to(b)
 if len(a.parts)>1 and a.parts[0] in ['unmodified_access','word_O2','store_only'] and x.name not in ['run.log','full.json','full0.iss','full.dis','build.py']:continue
 copy(x,out/'实验工程'/a)
for sibling in sorted(run.parent.iterdir()):
 if sibling==run or not sibling.is_dir():continue
 for x in sibling.rglob('*'):
  if x.is_file() and x.suffix in ['.json','.log','.tcl']:
   copy(x,out/'实物日志'/'首次独立备份'/x.relative_to(sibling))
for x in run.rglob('*'):
 if x.is_file() and (x.suffix in ['.json','.log','.tcl'] or x.parent.name=='cold_raw_sba_v2' and x.suffix=='.bin'):
  copy(x,out/'实物日志'/x.relative_to(run))
rep="""# Table VIII 15、16｜GSM 06.10 默认状态实物记录
同一固件、单次冷启动、默认未修调。输入使用已有 MiBench small.au 前 50 帧的 PCM 和 libgsm 1.0.22 独立编码参考流。每轮重新初始化状态，帧内保持连续，分别 8 轮 × 50 帧。周期计数只覆盖函数调用窗口，排除准备、状态初始化和输出哈希。独立墙钟未采集，16 MHz 帧率仅理论换算。

|方向|论文周期/帧|样片平均周期/帧|范围|差值|16 MHz 折算帧/s|
|---|---:|---:|---:|---:|---:|
"""
rows=[]
link=f'[默认组实测]({out.name}/实物报告.md)'
for i,x in enumerate(v):
 k=['编码','解码'][i]
 rep+=f"|{k}|{x['paper']}|{x['mean']:.4f}|{x['min']}–{x['max']}|{x['percent']:+.3f}%|{x['nominal_fps']:.3f}|\n"
 rows.append(f"| VIII | GSM {k} · 样片 | 已实测，评级待复核 | {x['paper']} | {x['mean']:.4f} | {x['percent']:+.3f}%，全字适配，50 帧 × 8 轮。{link} |")
 pat=rf'(?m)^\| VIII-{15+i} .*'
 old=re.search(pat,s).group()
 s=s.replace(old,f"| VIII-{15+i} GSM {k} | 样片已验收 · 400 帧校验及末轮输出通过 | 默认 CY63300 | 论文 {x['paper']} 周期/帧 | {link} · {x['mean']:.4f} 周期/帧，{x['percent']:+.3f}% · "+old.split('|')[5].strip()+' |')
rep+="""
## 证据与适用范围
- 编码累计 155,753,360 周期，解码累计 64,804,032 周期。两项各自八轮的 50 帧周期总和重复一致。
- 编码比论文高约 49.76%，解码低约 26.36%。同编译条件的 ISS 对照确认全字访问增加了动态指令数，尤其是状态更新及字节和半字提取。这个证据可解释与旧 RTL 的一部分差距。论文的原始实现和计时边界仍缺，当前证据不能定量分摊与论文的全部差距。
- 实验工程/per_frame.csv 记录 800 帧；末轮 1650 B 编码及 16000 B 解码逐字节核对，编码缓冲末两字节为采样对齐填充，不计入。逐帧 FNV 另与独立参考重算。双读邮箱一致，镜像与停驻地址已核验，原 64 KiB 与运行基线恢复。主 Flash 双备份仅保留在本机 D:/Temp/GSM16/gsm/board_runs。
- RV32IM -Os，GSM 算法保留。对字节、半字读采用对齐字读取和移位，写采用读改写，汇编转换预留四个临时寄存器。反汇编无子字访存。三基址全量 ISS、两套整核首帧 RTL 验证，后者不代表全部 400 帧。旧 RTL 204486 / 70364 周期使用原有子字操作，不能直接等同本轮。
- 下表用同一指令模拟器统计平均执行指令，不是 CPU 周期。前 3 项保留同一编译参数和寄存器预留，只改子字转换范围。第四项改变优化级别。不得直接将 ISS 指令增量认作样片周期差额。论文的实现、输入及计时边界尚不完全清楚。

|离线版本|编码指令/帧|解码指令/帧|
|---|---:|---:|
"""
for f,n in [('unmodified_access','不转换'),('store_only','只转换写'),('.','全字访问'),('word_O2','全字访问 -O2')]:
 x=json.loads((b/f/'full0.iss').read_text())['ex']
 rep+=f"|{n}|{x['0']/400:.2f}|{x['4']/400:.2f}|\n"
(out/'实物报告.md').write_text(rep,encoding='utf8')
s=s.replace('实物验收已由 10/18 推进至 12/18（66.67%）','实物验收已由 12/18 推进至 14/18（77.78%）').replace('| VIII | GSM 编码 / 解码 | 待上板 |','\n'.join(rows)+'\n| VIII | GSM 编码 / 解码 · 原 RTL | 已另测样片 |').replace('完整 GSM 编解码各 400 帧，后续验证字写适配 | 仅 RTL','GSM 编解码各 400 帧，已验证全字适配 | 样片及 RTL').replace('## 运行记录','## 运行记录\n\n- 2026-12-16 第五批 GSM 编解码各 400 帧，合计 14/18。'+link+'，默认状态，已恢复 V2C。')
assert '14/18' in s and s.count(link)>=5
(b/'progress_before.md').write_bytes(p.read_bytes())
tmp=p.with_suffix('.gsm16.tmp')
with tmp.open('x',encoding='utf8') as g:g.write(s)
tmp.replace(p)
assert p.read_text(encoding='utf8')==s
items=[x for x in out.rglob('*') if x.is_file() and x.name!='SHA256.txt']
(out/'SHA256.txt').write_text('\n'.join(hashlib.sha256(x.read_bytes()).hexdigest()+'  '+x.relative_to(out).as_posix() for x in sorted(items)),encoding='utf8')
print(out,len(items))

