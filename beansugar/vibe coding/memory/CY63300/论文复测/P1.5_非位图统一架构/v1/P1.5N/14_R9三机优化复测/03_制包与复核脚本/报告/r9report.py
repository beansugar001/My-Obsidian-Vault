from pathlib import Path
import sys,hashlib,zipfile,csv,io
from docx import Document
from docx.shared import RGBColor
from fractions import Fraction as Q
src,z=map(Path,sys.argv[1:3])
old=src.read_bytes()
assert hashlib.sha256(old).hexdigest()=='04b30715ac9cd35bb059a8be6e84eee095c0a14492ce33ea04f08d2a44c64368'
d=Document(src)
t=d.tables[4]
for key,store in [('R6D',z/'11_R6D夜间复测'),('R8B',z/'13_R8三机优化复测/05_正式回传/R8B')]:
    f=next(store.rglob('RETURN_'+key+'_FULL_DONE*.zip'))
    with zipfile.ZipFile(f) as a:
        assert a.testzip() is None
        ref=next(n for n in a.namelist() if n.endswith('metrics.csv'))
        for row in csv.DictReader(io.StringIO(a.read(ref).decode('utf-8-sig'))):
            variant=row.get('variant',row.get('task'))
            if row['scope']!='FULL' or variant not in ['F4','G7']:continue
            i=int(row['item'])
            name,pc,pr,unit={11:('FFT',110000,'145','FFT'),12:('IFFT',120000,'133','IFFT'),15:('GSM enc',260000,'61.5','frame'),16:('GSM dec',220000,'72.7','frame')}[i]
            val=Q(int(row['cycles']),int(row['units']))
            rate=16000000/val
            assert t.cell(i,0).text==name
            t.cell(i,0).paragraphs[0].runs[0].text=name+' '+variant
            for j,x,ref in [(3,val,Q(pc)),(4,rate,Q(pr))]:
                delta=100*(x/ref-1)
                run=t.cell(i,j).paragraphs[0].runs[1]
                num=f'{float(x):,.2f}' if j==3 and i>12 else f'{float(x):,.0f}' if j==3 else f'{float(x):.4f}'
                run.text=(' '+num+f'（{float(delta):+.2f}%）'.replace('-','−')+(' cyc/'+unit if j==3 else ''))
                run.font.color.rgb=RGBColor.from_string('C00000' if abs(delta)>5 else '000000')
for i,body in {
73:'XSim 全量结果覆盖 8 项。CRC32 用 2025.2，bitcount 用 2025.1，其余 6 项用 2022.2。bitcount 依次列原核 B2、扩展核 BF。另 10 项沿用样片结果。速率按 16 MHz 折算。',
76:'原核有 7 项的周期和速率同时进入 ±5%，包括 CRC32、FFT、IFFT、ADPCM 和 GSM 的编解码。计入扩展核 BF 共 8 项。样片单独统计，只有 ADPCM 解码达标。',
77:'P1.5N 下的 10_R6三机独立优化、11_R6D夜间复测、13_R8三机优化复测。样片数据见 VIII_离线审计证据/逐项核验.csv。',
91:'F0 查预先计算的索引表，用 93,264 周期。F4 在变换中计算位逆序索引，并按块做蝶形运算，用 110,925 周期。两版 512 点输出一致，F0 更快，F4 更接近论文。',
92:'与正变换共用 F4，含逆变换归一化。每次 123,171 周期，F0 为 105,008。两个方向各重复 250 次，计时均排除输入复制和结果核对。',
95:'G7 在长短时预测和线性预测中直接读字节或半字，省去整字读取后的移位和提取。每帧从 G0 的 389,383.40 降到 259,181.08 周期。50 帧连续处理，重复 8 轮，逐帧核对码流。',
96:'G6 把运算直接写在循环中。G7 在短时合成时调用定点乘法和饱和加减函数，每帧多用 60,176 周期。400 帧输出一致。G7 更接近论文，G6 更快。两版均只计解码函数，含后处理。',
99:'在 R6A、R6B、R6C、R6D 和 R8B 全量回传包中查 work/formal/runs。FFT 与 GSM 的逐次记录见 F4、G7 目录下的 per_call.csv。'
}.items():d.paragraphs[i].runs[1].text=body
target=Path(__file__).with_name('r9report.docx')
if 'publish' not in sys.argv:d.save(target)
else:
    with zipfile.ZipFile(target) as x:
        assert x.testzip() is None
    assert Document(target)._element.xml==d._element.xml
for i in (11,12,15,16):print([c.text for c in t.rows[i].cells])
if 'publish' in sys.argv:
    bak=z/'14_R9三机优化复测/04_备份'
    bak.mkdir(parents=True,exist_ok=True)
    with (bak/src.name).open('xb') as f:f.write(old)
    assert src.read_bytes()==old==(bak/src.name).read_bytes()
    tmp=src.with_suffix('.r9tmp')
    with tmp.open('xb') as f:f.write(target.read_bytes())
    tmp.replace(src)
    assert src.read_bytes()==target.read_bytes()
