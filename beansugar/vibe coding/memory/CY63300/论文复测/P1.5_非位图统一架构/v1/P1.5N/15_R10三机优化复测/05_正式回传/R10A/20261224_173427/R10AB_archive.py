from R10AB_recheck import *
def keep(p,s):
 if isinstance(s,str):s=s.encode('utf8')
 p.parent.mkdir(exist_ok=True,parents=True)
 if not p.exists():
  with p.open('xb') as file:file.write(s)
 assert p.read_bytes()==s,p
def save_csv(f,rows):
 buf=io.StringIO()
 csv.writer(buf).writerows(rows)
 keep(f,buf.getvalue().encode('utf-8-sig'))
def swaps():
 a=[((i*0x9e3779b9)^(i*0x85ebca6b))&0xffffffff for i in range(4096)]
 stack=[(0,len(a))];cnt=0
 while stack:
  lo,hi=stack.pop()
  if hi-lo<2:continue
  x=lo
  for j in range(lo,hi-1):
   if a[j]<a[hi-1]:
    cnt+=int(j!=x);a[j],a[x]=a[x],a[j];x+=1
  cnt+=int(x!=hi-1);a[x],a[hi-1]=a[hi-1],a[x]
  stack.extend([(lo,x),(x+1,hi)])
 assert a==sorted(a)
 return cnt
z=Path(sys.argv[1])
lab=z.parent
p=lab.parents[2]
links=[]
for f in map(Path,sys.argv[2:]):
 k=f.name.split('_')[1]
 q=k=='R10A'
 when='_'.join(f.stem.split('_')[4:6])
 out=z/'05_正式回传'/k/when
 keep(out/f.name,f.read_bytes())
 report,traces,warnings,ref,src=validate(z,out/f.name)
 for script in ('R10AB_recheck.py','R10AB_archive.py'):keep(out/script,Path(script).read_bytes())
 save_csv(out/'复算.csv',[['ID','阶段','XSim','轮数','合计周期','最小周期','最大周期','平均周期','折算秒' if q else '折算毫秒','周期偏差%','时间偏差%','达标','工作区地址']]+report)
 save_csv(out/'逐轮记录.csv',[['阶段','ID','轮次','起始','结束','差','累计摘要']]+traces)
 save_csv(out/'独立参考.csv',([['排序索引','无符号整数']]+list(enumerate(ref))) if q else ([['起点','终点','距离']]+[[i,i+32,v] for i,v in enumerate(ref)]))
 keep(out/'展开警告.txt','\n'.join(warnings))
 def io_counts(tid):
  with zipfile.ZipFile(f) as a:
   log=a.read(f.stem+'/work/formal/runs/'+tid+'/run.txt').decode()
   return tuple(map(int,re.search(r'BENCH_END cycles=(\d+) stores=(\d+) loads=(\d+)',log).groups()))
 vals={r[0]:int(r[7]) for r in report if r[1]=='FULL'}
 if q:
  n=swaps()
  x,y=io_counts('Q6'),io_counts('Q7')
  assert n==29171 and (vals['Q7']-vals['Q6'])==11*n*3 and all(y[i]-x[i]==3*5*n*3 for i in (1,2))
  intro='''## Qsort · 4,096 个无符号整数 × 5 轮

Windows XSim 2025.2。代码在每轮开始时按作者公式重新填入 4,096 个数，计时包围排序。六个版本的首轮参考数组与最终工作数组均逐项核对，30 轮累计摘要、固件自行逐项比对的状态及计时都正确。每版只有首轮与末轮的完整数组留在 RAM，中间各轮以累计摘要和程序检查为证。论文每次 0.40 秒，按 16 MHz 等价 6,400,000 周期，作为一项指标。

|版本|实现|周期/次|折算秒/次|偏差|
|---|---|---:|---:|---:|
'''
  names=['作者接口、标准库','通用快排、逐字节交换','整字交换','作者接口、精简库','通用快排、标准库复制','通用快排、精简库复制']
  detail='''Q7 在 ±5% 内。Q0 沿用作者的 qsort 接口，耗时 0.094341 秒。Q7 改成自实现分区和通用交换，包含三次 memcpy，保留为替代实现，论文实际使用的库版本仍待确认。

Q6 和 Q7 的 main.c 一致，运行同一分区策略。原包 program.dis 显示，两版在 0xb4、0xc8、0xdc 调用 memcpy。Q6 对齐的 4 字节复制走 lw/sw，Q7 的精简库走 lb/sb 循环。按相同输入及枢轴重放，每轮 29,171 次非自身交换，即 87,513 次复制。Q7 每轮多 962,643 周期（+17.02%），平均每次复制多 11 周期。整机 BENCH_END 中读、写各增加 1,312,695 次，恰等于 87,513 × 5 × 3。11 周期为成对差值推算的平均数。'''
 else:
  x,y=io_counts('D4'),io_counts('D7')
  assert x[2]-y[2]==308000 and vals['D4']-vals['D7']==65062
  intro='''## Dijkstra · 64 × 64 图，20 对起终点 × 25 批

Linux XSim 2025.1。每批取 0→32 至 19→51，包含各次重新初始化及距离写回，建图排除在外。五版图矩阵逐字核对，通过独立 Bellman–Ford 验证所有 2,500 个目标距离。按作者程序计时范围将 20 对作为一批，论文参考 950,000 周期、59 ms，论文所指的一次运行仍需确认。

|版本|实现|周期/批|16 MHz 折算 ms/批|周期偏差|耗时偏差|
|---|---|---:|---:|---:|---:|
'''
  names=['距离分桶','带索引最小堆','逐项扫描','分桶队列','组合键最小堆']
  detail='''D7 的两项偏差都在 ±5% 内。D4 与 D7 采用相同最小堆顺序，D7 将距离与顶点号打包，减少比较时查表。D7 每批节省 65,062 周期（6.24%）。整机 25 批读次数从 3,662,138 降至 3,354,138，写次数从 817,391 增至 817,891。D6 在这张图上最快。D7 的 976,784 周期对应 20 对，平均每对 48,839.2 周期。

作者公开程序用 FIFO 处理至队列为空，计时内累计目标距离。R10B 全部版本在目标距离确定后提前结束并写出距离。两者返回目标相同，计算其他顶点的工作量不同，需标为终点查询候选。'''
 lines=[]
 for name,r in zip(names,[r for r in report if r[1]=='FULL']):
  lines.append(f'|{r[0]}|{name}|{r[7]:,.0f}|{r[8]:.9f}|{r[9]:+.2f}%|'+('' if q else f'{r[10]:+.2f}%|'))
 note='# '+k+' 正式回传独立验收\n\n'+intro+'\n'.join(lines)+'\n\n'+detail+f'''

## 原始证据

- 下发包 {src.name} SHA-256 为 {sha(src.read_bytes())}。
- 本目录 {f.name} SHA-256 为 {sha(f.read_bytes())}。
- ZIP 清单、构建及任务配置、原作者源文件哈希、ROM 路径、工作量、M/E 寄存器及 0x2000E000 起的逐轮起止与摘要均已核对。work/formal/runs 下各版保留 run.txt、ram.txt 与 go.f。程序及反汇编在下发包 engine/table08/sources。逐轮记录、复算和参考输出均以 CSV 存档。
- 同一版各轮计时相同，输入也相同，不能据此推断随机输入的波动。{len(warnings)} 次展开均有 qtag 位宽警告。BASE_MODE 下 HAT 查询关闭，此次只验收软件基准。未启动新仿真。
'''
 keep(out/'复核说明.md',note)
 links.append('[['+(out/'复核说明').relative_to(p).as_posix()+'|'+k+' 验收与回传]]')
 print(out)
heading='## 2026-12-24 · R10A 与 R10B 正式回传已独立复核'
entry=heading+'''

- R10 三包均已回传。Qsort 六版各 5 轮，Q7 自实现快排和精简库复制为 0.413614 秒/次（+3.40%）。Q7 比 Q6 多用 17.02% 周期，作者接口 Q0 为 0.094341 秒。保留库实现敏感性对照。
- Dijkstra 五版各 25 批，2,500 个目标距离全部一致。D7 每 20 对 976,784 周期（+2.82%）、16 MHz 折算 61.049 ms（+3.47%），比 D4 少 6.24% 周期。与公开 FIFO 算法的终止条件不同。
- Table VIII 按替代实现候选累计原核 12/18，含 BF 扩展核 13/18。未将候选计为作者原代码复现。R12H 尚待正式回包，不重复调度 R10。Word 未修改。

'''+' · '.join(links)+'\n\n'
for f in [p/'各表优化策略.md',p/'CY63300_SEHTAG_论文复测进度表.md',lab/'04_执行看板.md',lab/'04_任务管理/下发登记.md']:
 raw=f.read_bytes()
 bk=z/'05_正式回传/双包复核前备份_20261224_173427'/f.name
 if heading.encode() not in raw:
  ix=raw.index('## 2026-12-24 · '.encode())
  keep(bk,raw)
  tmp=f.with_suffix('.r10ab_tmp')
  keep(tmp,raw[:ix]+entry.encode()+raw[ix:])
  assert f.read_bytes()==raw
  tmp.replace(f)
 assert f.read_bytes().replace(entry.encode(),b'')==bk.read_bytes()
print('synced')
