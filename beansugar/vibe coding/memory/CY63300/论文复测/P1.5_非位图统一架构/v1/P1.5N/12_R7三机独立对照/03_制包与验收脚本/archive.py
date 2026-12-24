from pathlib import Path
import sys,json,hashlib,zipfile,csv,io
from fractions import Fraction
from qa import checkzip
qa=Path('D:/CY_SIM/R7_QA')
z=Path(sys.argv[1])
root=z.parents[2]
assert z.name=='P1.5N' and root.name=='论文复测'
out=z/'12_R7三机独立对照'
dest=out/'01_发给同学'
proof=out/'02_验收'
scripts=out/'03_制包与验收脚本'
heading='## 2026-12-24 · R7 三机任务包已验收，待分发和正式回传'
def save(p,data):
    if isinstance(data,str):data=data.encode()
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():assert p.read_bytes()==data,p
    else:
        with p.open('xb') as f:f.write(data)
    assert p.read_bytes()==data
def cp(src,folder):
    save(folder/src.name,src.read_bytes())
hashes=[]
lines=[]
quick={}
for key,v in [('R7A','v4'),('R7B','v2'),('R7C','v2')]:
    b=qa/v
    f=next(b.glob(key+'_*.zip'))
    path=b/'qa'/key
    log=b/'qa'/(key+'_verify.log')
    assert 'recovery and scale PASS' in log.read_text(encoding='utf8')
    with zipfile.ZipFile(f) as h:checkzip(h,key)
    cp(f,dest)
    hashes.append(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.name)
    run=proof/key
    for src in (b/'qa').glob(key+'_*.log'):cp(src,run)
    cp(qa/('build'+v[1:]+'.log'),run)
    returns=sorted((path/'RETURN').glob('*.zip'))
    assert len(returns)==3
    for ret in returns:
        with zipfile.ZipFile(ret) as h:
            checkzip(h,ret.stem)
            summary=json.loads(h.read(ret.stem+'/summary.json'))
            assert summary['status']=='SMOKE_ONLY'
            metrics=list(csv.DictReader(io.StringIO(h.read(ret.stem+'/metrics.csv').decode('utf-8-sig'))))
            assert all(m['scope']=='DIAG' and not m['both_in5'] for m in metrics)
        cp(ret,run/'回传验收')
    for m in metrics:
        tid=m['task']
        num=int(m['item'])
        label={7:'置位计数',10:'定点运算',15:'编码',16:'解码'}[num]
        rc={7:7,10:120,15:260000,16:220000}[num]
        rp=Fraction({7:'2.29',10:'0.133',15:'61.5',16:'72.7'}[num])
        cyc=Fraction(int(m['cycles']),int(m['units']))
        speed=Fraction(16 if num in (7,10) else 16000000,1)/cyc
        diff=float(cyc/rc-1)*100
        gap=float(speed/rp-1)*100
        assert abs(float(m['diff_pct'])-diff)<0.00001 and abs(float(m['rate_diff_pct'])-gap)<0.00001
        quick[tid,num]=float(cyc)
        lines.append(f"|{key} · {tid} {label}|{m['units']}|{m['cycles']}|{float(cyc):,.6f}（{diff:+.2f}%）|{float(speed):,.6f}（{gap:+.2f}%）|{m['perf_unit']}|")
    for src in (path/'manual').rglob('*.f'):
        cp(src,run/'手动正式参数'/src.parent.name)
    assert (run/'手动正式参数').is_dir()
    print(key,len(metrics),hashes[-1])
save(dest/'SHA256SUMS.txt','\n'.join(hashes)+'\n')
for v in ['v2','v3']:
    hist=proof/'历史_勿分发'/v
    q=qa/v
    cp(next(q.glob('R7A_*.zip')),hist)
    for src in (q/'qa').glob('R7A*.log'):cp(src,hist)
    for src in (q/'qa/R7A/RETURN').glob('*.zip'):cp(src,hist)
for src in Path(__file__).resolve().parent.iterdir():
    if src.is_file():cp(src,scripts)
assert len(lines)==9
table='''|包与版本|诊断工作量|计时总周期|单位周期（相对论文）|16 MHz 折算速率（相对论文）|单位|
|---|---:|---:|---:|---:|---|
'''+'\n'.join(lines)
title='00_三机分工与验证记录'
text=f'''# R7 · Table VIII 三机分工与验证记录

2026-12-24。仅从 01_发给同学 取包。正式全量待回传。每人一包，独立解压到短英文路径，运行 01_START.cmd 或 bash 01_START.sh。结束后将 RETURN 中本次 ZIP 原样回传，遇到失败同样回传。05_STATUS 查询，03_RECOVER 按已通过的镜像恢复，04_COLLECT 补收。无需安装交叉编译器。XSim 无墙钟超时，编译和展开各 600 秒，单镜像保护上限 12 亿拍。工作盘至少空出 2 GiB，避免在 C 盘运行。

|建议分工|独立任务|正式规模与判断依据|
|---|---|---|
|同学一|R7A_Basicmath.zip|M0、M1、M2 各 200 万次。每 10 次含 6 次开方、3 次角度换算和 1 次求根。目标 120 周期/次、0.133 百万次/秒。保留三版，核查精度改善需要多少周期。|
|第三台空闲机器|R7B_GSM.zip|G5、G6 各编解码 50 帧 × 8 轮。目标编码 260,000 周期/帧、61.5 帧/秒，解码 220,000 周期/帧、72.7 帧/秒。与 R6D 不重复。若复用本机，等待 Gemini 当前任务完成。|
|服务器同学|R7C_Bitcount.zip|BP 和 BF 每版 8,192 字 × 1,200 轮，并运行全量 LUT8 交叉校验。目标 7 周期/字、2.29 百万字/秒。两版均使用扩展核。|

## 实际解压后的诊断结果

Windows，Vivado XSim 2022.2。下表只用于检查实验能否正确运行及选择后续研究方向。数据来自解压后实跑，正式成绩只取回传 ZIP 的 FULL 项。偏差按（复测值÷论文值−1）×100% 计算，未舍入周期和折算速率均在 ±5% 内才算达标。没有按主频缩放周期。

{table}

## 如何判断各组的收益

1. Basicmath 之前按 1144 乘角度，量化误差随角度累积。M1 乘高精度系数后再舍入，0° 至 359° 均与数学参考的 Q16 结果相符。M2 再把牛顿步长改为就近舍入。原来两个初值均停在 769/256，新算法的独立参考为 768/256。自检和输入序列保持一致。诊断只覆盖前 1,000 组，正式覆盖 20 万组，开方和迭代路径可能随输入改变。该定点组合来自本组 FW09，原论文的每个运算实现仍需独立核实。
2. GSM 只在指定编码函数恢复原生子字读取。G5 覆盖长时和短时预测，G6 再加入线性预测。诊断编码每帧减少 {quick['G5',15]-quick['G6',15]:,.1f} 周期。两组解码完全相同且明显快于论文。先核对 400 帧输出、状态连续性、逐帧调用范围和 R6D 的 G0 结果，再确定是否还需重新核对解码工作量。禁止人为补等待。
3. Bitcount 用同一个扩展核和相同的逐字循环。BP 单独加，BF 融合加，诊断每字节省 {quick['BP',7]-quick['BF',7]:.4f} 周期。新种子 0x43B91D27 的独立参考每轮 131,287，正式累计应为 157,544,400。R6A 旧种子及原核对照单独保存。未验证扩展核的布线、工作频率和资源。

## 验收范围及复核位置

- 三个最终包，7 个诊断镜像均通过 XSim，14 个正式及诊断镜像从源码重建，BIN 和 HEX 一致。每包检查自动打包、手动补收及复用已通过诊断产生的 3 个回传 ZIP，包括内部 CRC、SHA-256 和状态。7 组手动正式参数均指向正式镜像并运行至结束。正式启动和恢复分支在启动全量仿真前截断检查，确认诊断失败会阻止正式运行。已验证摘要篡改和短测冒充正式会被拒绝。Linux 脚本未在 Linux 上实跑。未上板，未做综合和布局布线。
- 02_验收 下各包的回传验收目录保存原始日志、RAM 和计量文件。GSM 跟踪逐帧摘要与周期，Basicmath 检查逐轮摘要和起止拍，Bitcount 检查每条指令写回、累计结果与输入。查看各包的 verify.log 和 rebuild.log 复核调度和重编。
- 保留 R7A 早期失败。v2 的独立校验误把精确数学根 768 代入截断迭代，导致两项 M2 摘要字段报错。按有理数模拟步长截断后，M0 正式参考与 FW09 留档 0x46d30985 一致。v3 两组重验通过，v4 才是包含第三组就近舍入的下发版。旧版与新版 M0、M1 的固件不变。M2 版本名与寄存器字段 M2 含义不同。构建初期的链接段回退警告经重排段位置消除，前后四个镜像逐字节相同。
- 03_制包与验收脚本供项目内部复查，build.py 依赖本机既有 R6 和 R5 源目录。收件人只需各自 ZIP，在内部使用 rebuild.py 即可复核固件。
'''
save(out/(title+'.md'),text)
body=f'''Table VIII 新增三包 7 组。正式结果待回传，本轮诊断不改变达标项数。R7A 为原版、角度延后舍入、再修正牛顿步长，每版正式 200 万次。R7B 比较预测模块原生读取，每方向 400 帧。R7C 用相同扩展核和新种子比较分步及融合累加，每版 9,830,400 字。此前 R6A、R6B 和 Gemini 所跑 R6C/R6D 独立归档。

Windows XSim 2022.2 解压诊断 7/7 通过，14 个镜像重建一致。以下仅列诊断周期。Basicmath 三版 {quick['M0',10]:.4f} / {quick['M1',10]:.4f} / {quick['M2',10]:.4f} 周期/次。GSM 编码 {quick['G5',15]:,.1f} → {quick['G6',15]:,.1f}，解码均 {quick['G6',16]:,.1f} 周期/帧，需核对全量。Bitcount BP/BF 为 {quick['BP',7]:.6f} / {quick['BF',7]:.6f} 周期/字。全量按周期、16 MHz 折算速率双指标 ±5% 验收。

[[P1.5_非位图统一架构/v1/P1.5N/12_R7三机独立对照/{title}|三包下载位置、指标、旧版失败与验收证据]]'''
for p in [root/'各表优化策略.md',root/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
    raw=p.read_bytes()
    if heading.encode() not in raw:
        pos=raw.index('## 2026-12-24 · R6A'.encode())
        save(out/'04_修改前备份'/p.name,raw)
        tmp=p.with_suffix('.r7_tmp')
        save(tmp,raw[:pos]+(heading+'\n\n'+body+'\n\n').encode()+raw[pos:])
        assert raw==p.read_bytes()
        tmp.replace(p)
    assert p.read_bytes().count(heading.encode())==1
    print('updated',p.name)
print(table)
