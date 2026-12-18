from analysis78 import *
import hashlib,shutil,collections,difflib
analyze()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cp(p,d):
 d.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
for m,d in dirs.items():
 dst=out/m
 assert sha(w/(m+'.dcp'))==sha(d/'core.dcp')
 for p in d.iterdir():
  if p.suffix in ('.log','.rpt','.jou','.tcl','.txt','.xdc','.cmd','.dcp','.lst'):cp(p,dst)
 src=P('V7' if m=='R7' else 'R8')
 for p in (src/'rtl').glob('*.v'):cp(p,dst/'rtl_snapshot')
 for k in ('config.txt','build.tcl','core.xdc'):cp(src/k,dst/'workspace')
for p in w.iterdir():
 if p.suffix in ('.log','.rpt','.paths','.nets','.tcl','.jou'):cp(p,out/'DCP复核')
for p in P('R8/resume/R8').glob('old_*'):cp(p,out/'R8/综合')
for p in ['r8.py','restart_r8.ps1','analysis78.py','review78.py']:cp(P(p),out/'脚本')
counts=[['rev','top1000','name','count']];fans=[['rev','net','flat_pins','loads_excluding_driver']]
for m in dirs:
 pairs=[l.split() for l in (w/f'{m}.paths').read_text().splitlines()]
 assert len(pairs)==1000
 for title,func in [('source',lambda p:p[1]),('dest_top',lambda p:re.split(r'[\[/]',p[2])[0]),('dest_register',lambda p:p[2].split('/')[-2].split('[')[0])]:
  counts.extend([m,title,k,v] for k,v in collections.Counter(map(func,pairs)).most_common())
 for l in (w/f'{m}.nets').read_text().splitlines():
  name,n=l.split()
  if re.match(r'^(query_target\[|u_hat/u_hat_par/bank_addr\[)',name):fans.append([m,name,n,int(n)-1])
save('endpoints.csv',counts);save('fanout.csv',fans)
save('compare.csv',[['指标','R7','R8','R8-R7','相对差%']]+[[k,x,y,y-x,(y-x)/x*100 if x>0 else ''] for k,x,y in [('LUT',33056,34025),('FF',16915,16938),('HAT LUT',23440,25436),('HAT FF',10671,10689),('MC LUT',760,657),('MC FF',434,434),('WNS ns',-58.966,-27.950),('TNS ns',-969486.312,-472420.625),('WHS ns',.132,.122),('违例端点',34776,34004),('MHz估算',1000/68.966,1000/37.950),('最差路径布线ns',63.757,32.875),('query_target[7]',800,48),('max nonclock',6964,6987),('total W',.274,.227),('dynamic W',.169,.122),('static W',.105,.104),('hat W',.131,.087)]])
(out/'复盘.md').write_text("""# CY63300 · R7 / R8 整核实现复盘 · 2026-12-18

**R8 布线完成，未达到 100 MHz。** 重新用 Vivado 2022.2 打开两个原始 core.dcp 的哈希一致副本，提取扇出、最差 1000 个建立时间端点和分组路径。未改 RTL、未重新实现、未上板。比较对象为 tinyriscv 整核 OOC，xc7z020clg400-1、10 ns，256 项 HAT，8 路分配，MATCH_MODE=2，8 项 MC。R7 使用已完成的 Quick 版，另一个 r7ctrl 临时目录只有未完成日志，未混用。R8 在分组复制之外还引入 AggressiveFanoutOpt 与 Explore，不能把全部收益归于复制。工作区 RTL 快照作结构解释，判定以布线报告与 DCP 为准。

|布线后指标|R7|R8|变化|
|---|---:|---:|---:|
|已布通网络 / 错误|38954 / 0|41851 / 0|+2897 / 0|
|查询地址第 7 位负载|800|48|−94%|
|非时钟最大扇出 u_bnbcache/clear|6964|6987|+23|
|LUT|33056|34025|+969|
|FF|16915|16938|+23|
|HAT LUT / FF|23440 / 10671|25436 / 10689|+1996 / +18|
|MetaCache LUT / FF|760 / 434|657 / 434|−103 / 0|
|WNS / TNS ns|−58.966 / −969486.312|−27.950 / −472420.625|+31.016 / +497065.687|
|建立违例 / 检查端点|34776 / 41913|34004 / 38372|约 83.0% → 88.6%|
|WHS / 保持违例|+0.132 / 0|+0.122 / 0|均通过|
|单时钟频率粗估 MHz|14.50|26.35|约 +81.7%|
|最差路径逻辑 / 布线 ns|5.044 / 63.757|5.023 / 32.875|−0.021 / −30.882|
|片上总功耗 W|0.274|0.227|−0.047|
|动态 / 静态 W|0.169 / 0.105|0.122 / 0.104|−0.047 / −0.001|
|HAT 层次估计 W|0.131|0.087|−0.044|

频率近似 1000/(10−WNS)，没有做频率扫描。两版均有 118 输入与 172 输出未设接口延迟，不代表完整 SoC 或硅片。vectorless 中等置信度，10 ns 约束下默认活动估计；分项已舍入。信号估算 80→54 mW、逻辑 50→30 mW。HAT 按层次拆分，不能再与信号/逻辑相加。缺同输入 SAIF 与达标时钟，不宣称实测节能。R8 HAT 占全核 LUT 约 74.8%，其他层合计减少 1027 LUT。两版均 4 DSP、无块 RAM 使用。

## 路径证据

R7 最差从 inst_ff[2] 至 extent[12][13]，query_target[7] 单段 20.801 ns，hat_q_found 10.686 ns。R8 每 16 项复制地址，顶层 17 位各 48 负载，272 条 bank_addr 分支中 144 条为 48、112 条为 32、16 条为 16。fanout.csv 对单驱动网以 FLAT_PIN_COUNT 减一，路径上的 fo 交叉确认。最大非时钟扇出仍是 clear，不能按扇出榜直接判断时序瓶颈。

R8 最差从 group_cursor[3] 的复制寄存器至 hat_table[20][8]，25 级，37.898 ns，其中 86.746% 是布线。R8/rtl_snapshot/hat_core_param.v 约 389–400、493–520 行可见分组地址匹配、优先选择与动态写槽。有效 OID 可直选，其他情况默认 16 路地址匹配，区别于 8 路空位分配。综合网名可能共享逻辑，路径证明存在组合依赖，不证明运行中每条释放都走回退。

|网名简写|扇出|源→目标 SLICE|ns|
|---|---:|---|---:|
|pm_free_alloc_hit1197_out|154|X106Y71→X57Y19|4.899|
|group_cursor[3] 副本|103|X83Y74→X49Y36|3.627|
|last_freed_addrs…i_27|1|X55Y18→X88Y54|3.082|
|pm_free_alloc_hit341_out|2|X90Y22→X101Y84|2.820|
|p_1_in40_in[7]|5|X49Y36→X90Y20|2.764|
|last_freed_addrs…i_2032|64|X57Y19→X39Y16|2.674|
|hat_table…i_6|176|X97Y76→X58Y133|2.615|

七段合计 22.481 ns，约占这条路径布线 68.4%。坐标为逻辑单元位置，不等于实际线长。即便扇出 1 也有 3.082 ns。保持当前逻辑和时钟项不变，留给布线约 4.925 ns；只去掉最慢一根网仍差 23.051 ns。

第二条从 inst_ff[0] 到 csr_rdata_ff[9]，WNS −27.904 ns，39 级逻辑 7.011 ns、布线 30.838 ns。地址主干与分支分别 3.049、2.207 ns，后续还要走范围比较、安全控制与流水寄存器选择。经过 MC 的最差 WNS −27.768 ns。修完第一条仍然只能约 26.38 MHz。最差 1000 个端点中 781 个来自同一 group_cursor 副本，219 个来自 ID/EX。前者涉及内存池位图 242、magic 表 207、HAT 178、可用位图 140 等。R7 同样选样全部来自 ID/EX。该分布仅代表最差子集，不等于所有违例比例或执行频率。

## 下一轮单变量实验建议

1. 固定器件、时钟、输入、综合和实现策略。先对 R7 原 RTL 补同策略实现，隔离工具策略贡献。R8 作为分支共同基线。不要放宽时钟、删检查或随意添加假路径。
2. HAT 分支先锁存请求和分组索引，再局部比较并寄存命中向量，下一拍优先编码并锁存槽号，再读出元数据做校验，最后本地译码提交。分离 OID 快径和回退路径。仅提交一次，保持隔离、代际和错误取消语义。按实际阶段 slack 细分，不能假设均分延迟。
3. 同时另建查询分支，先寄存有效地址、访问类型和 PID，再分组比较、局部归并、全局选择，最后寄存授权及异常，阻断直通 CSR、extent 和全局冻结链。保留最高槽优先和释放标志合并。用 valid/ready、flush 与旁路避免请求重放。缓存命中快径要核对失效和代际。先分别测两个分支，再合并。
4. 在寄存器边界清晰后单独试分银行存储、局部写使能和物理分区。BRAM 同步读需要重算拍数，先验证多端口需求与 LUT/FF 再决定。不要直接把 D8 Free FIFO 的周期收益当 MHz 收益。若仍有高延迟，按路径坐标检查拥塞，再试软区域约束。
5. 每版先做功能回归及 Table IV、X、XII 周期回归，再做 OOC 路由，输出各组 WNS、TNS、WHS、违例端点、资源和相同活动文件功耗。验收需 10 ns 下 WNS、WHS 非负，TNS、THS 和路由错误为零，审计未约束路径与 DRC。另比较每次操作时间与吞吐；新增流水可能增加周期。100 MHz 是目标，暂无法保证。

## 证据索引

[指标](compare.csv) · [最慢十条路径](paths.csv) · [逐段布线](segments.csv) · [扇出](fanout.csv) · [端点统计](endpoints.csv) · [R7 路径](R7/paths.rpt) · [R8 路径](R8/paths.rpt) · [复核 Tcl](DCP复核/review.tcl)

每版目录包含 core.dcp、vivado.log、时序 timing.rpt、功耗 vectorless.rpt、资源 hierarchy.rpt、路由 route.rpt、check.rpt 和 DRC。复核 Tcl 需要把两份 core.dcp 分别复制为当前目录 R7.dcp、R8.dcp 后执行。原绝对路径见脚本。未改历史版本与正式评级。
""",encoding='utf8')
(out/'SHA256.txt').write_text('\n'.join(sha(p)+'  '+p.relative_to(out).as_posix() for p in sorted(out.rglob('*')) if p.is_file() and p.name!='SHA256.txt'),encoding='utf8')
