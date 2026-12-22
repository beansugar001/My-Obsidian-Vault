from pathlib import Path
import zipfile,hashlib,csv,json
here=Path(__file__).resolve().parent
root=Path('D:/CY_SIM/P15M')
snap=json.loads((here/'snapshot.json').read_text(encoding='utf8'))
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
files={}
def add(p,h=None):
 p=Path(p)
 if h:assert digest(p)==h,p
 files[p.relative_to(root).as_posix()]=p
for row in list(csv.reader((here/'M同批复算.csv').read_text(encoding='utf-8-sig').splitlines()))[1:]:
 add(row[-2],row[-1])
for g,i,n,v,h in snap['M4']:
 b='03_m2_traj/sim_BASE' if g=='base' else '04_m3_cand/sim_M3_HAT_G0'
 add(root/b/f'run_m4_{g}_r{i}.txt',h)
for p in root.glob('*/sim_*/run_diag_R*.txt'):
 if 'SIM_PASS ' in p.read_text(errors='replace'):add(p)
for p in ['05_m4_table4/m4_table4_unified.csv','05_m4_table4/m4_table4_summary.json','03_m2_traj/m2_trajectories.csv','04_m3_cand/m3_candidates.csv','04_m3_cand/fw_build/m3_R3_nearfull_S2_ak2.dis','05_m4_table4/fw_build/m4_base_r3.dis','05_m4_table4/fw_m4_table4.c','05_m4_table4/run_m4_table4.py']:
 add(root/p)
with zipfile.ZipFile(here/'P15M_复核原始记录.zip','w',zipfile.ZIP_DEFLATED) as z:
 for name,p in files.items():z.write(p,name)
 z.writestr('SHA256.txt',''.join(digest(p)+'  '+name+'\n' for name,p in files.items()))
with zipfile.ZipFile(here/'P15M_复核原始记录.zip') as z:assert not z.testzip()
docname='各项实验差距及其解释_论文原表版.docx'
summary=f"""# 12 月 23 日复测汇报要点

数据截于 2026-12-22 {snap['stamp']}。[[{docname}|打开 Word 原表对照]]。汇报按偏差绝对值 ≤5% 计入，快于目标超过 5% 仍计超差。仅整理与独立复算，未重新运行实验。

- **能确认的改进**　同批两种 BASE 链表对照，空闲池循环、隔离重用每笔各少 5 拍。表 V 防护 SoC 经同步 BRAM 与影子表调整，LUT 和 FF 分别下降 56.63% 与 64.33%。表 X 能逐笔核对九次释放后使用和一次代际不符。
- **不要合并的数值**　表 IV 第 2 页主表已采用 M4 正式同批十行，旧版仅作比较。第 15 页有独立短测。表 XII 首笔与连续分配负载不同。表 XIV 原计时与扣对照列不混用。表 VIII 样片周期与 16 MHz 折算分列。
- **尚未达到**　表 VI 时序、表 VII 同条件中断、表 XII 全容量、表 XIV 热点和表 IX、图 6、7 完整程序结果。具体方法和偏差解释见各表下方，表 IV 新版和表 VIII 分项见文末。

## P1.5M 已取得完整日志的项目

|分组|表 IV 行|合计操作数|每笔净周期|
|---|---:|---:|---:|
"""
for g,i,n,v,h in snap['M4']:
 summary+=f"|{'BASE' if g=='base' else 'SEHTAG'}|{i}|{n:,}|{v:.6f}|\n"
summary+="""
分段使用（总周期－配对空窗）÷笔数，读写子场景等权。仅记录快照内完整的 SIM_PASS。首行防护十万笔全部重用旧块。

[[P15M_复核原始记录.zip]] 包含已纳入的 M2、M3、M4 日志、近满反汇编及校验清单。[[M同批复算.csv]] 可逐项查 28 条对照，[[snapshot.json]] 保存生成时读取的 M4 日志摘要与报告底稿哈希。脚本依赖原机器目录，之后直接运行会读取新增日志。本快照不覆盖正在生成的正式结论。
"""
(here/'汇报要点.md').write_text(summary,encoding='utf8')
print(len(files),digest(here/'复测汇报.docx'))
