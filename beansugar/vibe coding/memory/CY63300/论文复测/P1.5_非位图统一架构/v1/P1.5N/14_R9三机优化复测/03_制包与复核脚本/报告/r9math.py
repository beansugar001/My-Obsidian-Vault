from pathlib import Path
from docx import Document
from docx.shared import RGBColor
import sys,hashlib,json,zipfile
z=Path(sys.argv[1])
folder=Path(__file__).resolve().parent
report=folder/'r9report.docx'
src=Path(sys.argv[2])
assert hashlib.sha256(report.read_bytes()).hexdigest()=='763efd6c9d0b50d014a8ac25c8f004350df772911576ff6464cf8763a8171d9d'
assert src.read_bytes()==report.read_bytes()
v=json.loads((z/'13_R8三机优化复测/05_正式回传/R8A/20261224_124807/复核.json').read_bytes())['results']
d=Document(report)
t=d.tables[4]
r=t.rows[10]
assert r.cells[0].text=='basicmath'
r.cells[0].paragraphs[0].runs[0].text='basicmath M3'
for j,field,diff in [(3,'cyc','dc'),(4,'mops','dr')]:
    run=r.cells[j].paragraphs[0].runs[1]
    run.text=' '+(f"{v['M3'][field]:.4f}（{v['M3'][diff]:+.2f}%）".replace('-','−'))+(' cyc/op' if j==3 else '')
    run.font.color.rgb=RGBColor.from_string('C00000' if abs(v['M3'][diff])>5 else '000000')
for n,body in {
73:'XSim 全量结果覆盖 9 项。CRC32 用 2025.2，bitcount 和 basicmath 用 2025.1，其余 6 项用 2022.2。bitcount 依次列原核 B2、扩展核 BF。另 9 项沿用样片结果。速率按 16 MHz 折算。',
76:'原核 8 项的周期和速率同时进入 ±5%，包括 CRC32、basicmath、FFT、IFFT、ADPCM 和 GSM 的编解码。计入扩展核 BF 共 9 项。样片单独统计，只有 ADPCM 解码达标。',
90:'每 10 次运算含 6 次开方、3 次角度换算、1 次求根，共 200 万次。M2 修正舍入后每次 117.1994 周期。M3 用 1,440 字节的角度表替代计算，20 轮输出摘要一致，每次多 1.2 周期，更接近论文。',
99:'在 R6A、R6B、R6C、R6D、R8A 和 R8B 回传包中查 work/formal/runs。M3 逐轮记录见 ram.txt，F4 和 G7 逐次记录见 per_call.csv。'
}.items():d.paragraphs[n].runs[1].text=body
out=folder/'r9math.docx'
if 'publish' not in sys.argv:d.save(out)
else:
    assert Document(out)._element.xml==d._element.xml
    with zipfile.ZipFile(out) as a:assert a.testzip() is None
    backup=z/'14_R9三机优化复测/04_备份/补入R8A之前.docx'
    if not backup.exists():
        with backup.open('xb') as stream:stream.write(report.read_bytes())
    assert backup.read_bytes()==src.read_bytes()==report.read_bytes()
    tmp=src.with_suffix('.r9math_tmp')
    with tmp.open('xb') as stream:stream.write(out.read_bytes())
    tmp.replace(src)
    assert src.read_bytes()==out.read_bytes()
print([c.text for c in r.cells])
