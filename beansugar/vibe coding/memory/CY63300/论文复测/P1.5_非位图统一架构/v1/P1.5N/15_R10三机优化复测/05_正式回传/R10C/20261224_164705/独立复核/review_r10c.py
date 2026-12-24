from pathlib import Path
import sys,hashlib,struct,zipfile,io,csv,json,re
from fractions import Fraction as F
assert __debug__
z=Path(sys.argv[1])
out=z/'15_R10三机优化复测'
d=out/'05_正式回传/R10C/20261224_164705'
loc=Path('D:/sim/R10C')
source=Path(r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\test\benchmarks\patricia.c')
keys=[int(s,16) for s in re.findall(r'0x[\da-fA-F]{8}',source.read_text(encoding='utf-8-sig').split('pat_test_keys[] = {')[1].split('};')[0])]
assert len(keys)==64
expected=bytes(max(i+1 for i,k in enumerate(keys) if k>>8==q>>8) for q in keys)
def sha(b):return hashlib.sha256(b).hexdigest()
f,=d.glob('RETURN_R10C*.zip')
assert f.read_bytes()==(loc/'RETURN'/f.name).read_bytes()
sent=out/'01_发给同学/R10C_Patricia.zip'
assert sha(sent.read_bytes())=='21dcb731a52fbc1972f50d7e591bee77736f09c8f6d49324664b76da0fa0ba7d'
def check(z,name):
    assert z.testzip() is None
    names=z.namelist()
    assert len(names)==len(set(names))
    prefix=name+'/'
    manifest=prefix+'SHA256SUMS.txt'
    files={manifest}
    for line in z.read(manifest).decode().splitlines():
        sig,key=line.split('  ',1)
        assert sha(z.read(prefix+key))==sig
        files.add(prefix+key)
    assert set(names)==files
with zipfile.ZipFile(sent) as a,zipfile.ZipFile(f) as b:
    check(a,'R10C');check(b,f.stem)
    for n in a.namelist():assert a.read(n)==(loc.parent/n).read_bytes()
    def data(key):return b.read(f.stem+'/'+key)
    assert data('inputs.txt')==a.read('R10C/SHA256SUMS.txt')
    sm=json.loads(data('summary.json'))
    assert sm['status']=='FULL_DONE' and sm['input_sha256']==sha(data('inputs.txt')) and not sm['error']
    assert len(sm['rows'])==12 and all(x['status']=='PASS' for x in sm['rows'])
    assert json.loads(data('tasks.json'))==json.loads(a.read('R10C/config/tasks.json'))['tasks']
    metrics=list(csv.DictReader(io.StringIO(data('metrics.csv').decode('utf-8-sig'))))
    assert len(metrics)==12
    rows=[];hits=[]
    for mode,n in [('smoke',64),('formal',50000)]:
        gold=(expected*((n+63)//64))[:n]
        sig=2166136261
        for v in gold:sig=((sig^v)*16777619)&0xffffffff
        for i in range(4,10):
            k='P'+str(i)
            tag=k+('_diag' if n==64 else '')
            path='work/'+mode+'/runs/'+k+'/'
            assert json.loads(a.read('R10C/engine/table08/sources/'+tag+'/provenance.json'))['patricia.c']==sha(source.read_bytes())
            txt=data(path+'run.txt').decode()
            for suffix in ['go.f','run.txt','ram.txt','compile.txt','elab.txt','x.f','e.f']:
                assert data(path+suffix)==(loc/'work/R10C'/mode/'runs'/k/suffix).read_bytes()
            assert txt.count('BENCH_END ')==1 and 'xsim v2022.2' in txt and 'Exiting xsim' in txt and '/images/'+tag+'.hex ' in txt
            assert not re.search('EXCEPTION_ACCESS_VIOLATION|^ERROR:|SIM_TIMEOUT|SIM_FAIL',txt,re.M)
            ram=struct.pack('<16384I',*(int(t,16) for t in data(path+'ram.txt').split()))
            assert ram[:n]==gold and struct.unpack_from('<64I',ram,0xe000)==tuple(keys)
            m=struct.unpack_from('<16I',ram,0xf000)
            assert all(int(re.search(r'^M'+str(j)+r'=([A-Fa-f0-9]+)',txt,re.M)[1],16)==x for j,x in enumerate(m))
            assert m[4:8]==((n+63)//64,1,n,i) and m[2]==sig and m[10]==63+len(set(x>>8 for x in keys))
            total=m[9]-m[8]
            assert m[3]==total>0 and int(re.search('BENCH_END cycles=(\\d+)',txt)[1])>m[9]
            cost=F(total,n);rate=16000/cost;dc=100*(cost/600-1);dr=100*(rate/F('26.7')-1)
            passed=max(abs(dc),abs(dr))<=5
            t,=[x for x in metrics if x['task']==k and x['scope']==('FULL' if mode=='formal' else 'DIAG')]
            assert int(t['cycles'])==total and int(t['units'])==n and abs(float(t['diff_pct'])-float(dc))<1e-6 and abs(float(t['rate_diff_pct'])-float(dr))<1e-6
            assert t['both_in5']==(str(passed) if mode=='formal' else '')
            if mode=='formal':
                if passed:hits.append(k)
                rows.append(f'|{k}|{m[8]}|{m[9]}|{total:,}|{float(cost):.5f}|{float(dc):+.3f}%|{float(rate):.5f}|{float(dr):+.3f}%|')
    assert hits==['P9']
    print(*rows,sep='\n')
    print('SHA',sha(f.read_bytes()),'keys',len(keys),'unique',len(set(k>>8 for k in keys)),'output',sha(gold),hex(sig),'checked 300000 formal results')
if '--archive' in sys.argv:
    def save(p,x):
        if isinstance(x,str):x=x.encode()
        p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists():
            with p.open('xb') as fp:fp.write(x)
        assert p.read_bytes()==x
    pr=d/'独立复核'
    save(pr/'review_r10c.py',Path(__file__).read_bytes())
    note='''# R10C · Patricia 全量独立核验

2026-12-24，Vivado XSim 2022.2。控制台记录从 16:08:52 至 16:47:05，含诊断、正式运行和打包，退出码 0。已核对下发 ZIP、本机解压目录、输入文件清单、正确镜像和本机与 Obsidian 的回传 ZIP。6 组诊断及 6 组正式均通过。只以正式数据判断 ±5%。

|版本|起始 M8|结束 M9|总周期 M3|周期/次|周期偏差|16 MHz 千次/秒|速率偏差|
|---|---:|---:|---:|---:|---:|---:|---:|
'''+ '\n'.join(rows)+'''

仅 P9 两项均在闭区间 ±5%。P9 结束与开始之差为 28,634,970 拍，除以 50,000 得 572.6994。速率为 16,000 ÷ 572.6994 千次/秒。BENCH_END 的 30,142,853 拍包含启动和校验，不能拿来替代函数窗口。速率按 16 MHz 折算，未实测芯片频率。P9 诊断 571.515625 拍，正式增加 1.183775 拍/次。

P4 使用结构体清零。P5 改用 C 库 memset，P6 恢复掩码槽处理，P7 换用小型 C 库。P8 用前导零计数寻找首次分支，P9 直接写入内部节点的键、分支位和子节点，只对未赋值的掩码区及计数字段清零。相对 P8，P9 每次减少 77.99668 周期，降幅约 11.99%。P4 更快。P9 是 R10 中最接近论文的候选，不能据此还原作者未公布的实际库和输入轨迹。

从公开 patricia.c 提取全部 64 个地址，包含 30 个不同 /24 前缀。每版 781 整批另加 16 次，最后一批仍建完整树，总计建树 782 次，计时包括建树、插入、查找与索引写回。按每个前缀最后写入者独立生成全部返回索引，六版 300,000 笔逐字节一致，六版正式摘要均为 0x89b115e5。范围限这组公开地址和同一机型上的重复验证。P5 旧包退出异常在本轮未复现。

原始证据位于相邻回传包的 work/formal/runs/P4 至 P9 目录，查 run.txt、ram.txt 和 go.f。原始文件和 Gemini 的核验摘要均保留。

回传 SHA-256 为 `'''+sha(f.read_bytes())+'''`。
'''
    save(pr/'R10C_全量独立验收.md',note)
    root=z.parents[2]
    heading='## 2026-12-24 · R10C Patricia 正式回传已独立复核'
    entry=heading+'''

6 版各 50,000 次，30 万条索引全部与独立参考一致。P9 的 M9−M8 为 28,634,970 周期，平均 572.6994 周期/次（−4.55%），16 MHz 折算 27.93787 千次/秒（+4.64%），为本包唯一双达标版。P9 比 P8 少用 11.99% 周期，P4 更快。使用作者 64 个地址循环并计入 782 次建树，实际论文地址轨迹和重建频率待确认。R10A、R10B 仍待正式回传。按同一候选统计规则，Table VIII 原核 9/18，计入 BF 共 10/18，尚未改动桌面 Word。

[[P1.5_非位图统一架构/v1/P1.5N/15_R10三机优化复测/05_正式回传/R10C/20261224_164705/独立复核/R10C_全量独立验收|六版全量计数、折算及证据]]

'''
    for p in [root/'各表优化策略.md',root/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
        raw=p.read_bytes()
        if heading.encode() not in raw:
            idx=raw.index('## 2026-12-24 · Table VIII R10 正式复测待分发'.encode())
            save(out/'04_备份/验收R10C之前'/p.name,raw)
            tmp=p.with_suffix('.r10c_tmp')
            save(tmp,raw[:idx]+entry.encode()+raw[idx:])
            assert p.read_bytes()==raw
            tmp.replace(p)
        assert p.read_bytes().count(heading.encode())==1
        print(p.name)
