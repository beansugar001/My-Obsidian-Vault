"""Read the P1.5N archive and build a source and measurement cross-check."""
import csv
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Run without -O")
base = Path(sys.argv[1])
out = Path(sys.argv[2])
out.mkdir(exist_ok=True)
n8 = base/"05_本机优化/N8O1_CRC32_ADPCM/20261223_1246"
r5 = base/"08_R5三机分发"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(z, name):
    return z.read(z.namelist()[0].split('/')[0]+"/"+name)


def verify(path):
    z = ZipFile(path)
    assert z.testzip() is None
    records = read(z, "SHA256SUMS.txt").decode("utf-8-sig").splitlines()
    assert len(z.namelist()) == len(records)+1
    for line in records:
        expected, rel = line.split("  ", 1)
        assert sha(read(z, rel)) == expected
    print(path.name, sha(path.read_bytes()), len(records))
    return z


def binary(z, path):
    words = read(z, path+".hex").split()
    raw = b"".join(struct.pack("<I", int(x,16)) for x in words)
    assert raw == read(z, path+".bin")
    return raw


old = verify(base/"01_发给同学/CY63300_P15N_SERVER_R4.zip")
new = verify(r5/"R5A_服务器.zip")
opt = verify(next((n8/"06_服务器补跑包").glob("N8O1_SERVER*.zip")))
files = [name.split("/",1)[1] for name in new.namelist()]
for folder in ("engine/rtl/", "engine/table07/", "engine/table08/", "engine/common/validators.py"):
    names = [name for name in files if name.startswith(folder)]
    assert names and all(read(old,n)==read(new,n) for n in names)
    print(folder,len(names),"identical")
original = {t["id"]:t for t in json.loads(read(old,"config/tasks.json"))["tasks"]}
tasks = json.loads(read(new,"config/tasks.json"))["tasks"]
assert len(tasks)==16
assert all({k:v for k,v in t.items() if k!="group"}==original[t["id"]] for t in tasks)
with (base/"03_输入核验.csv").open(encoding="utf-8-sig") as f:
    historic = list(csv.DictReader(f))
rows = []
for task in tasks:
    if task["mode"]=="irq":
        binary(new,"engine/table07/prebuilt/"+task["img"])
        ret = next((r5/"02_验收记录/v2"/"R5A"/"RETURN").glob("*_"+task["group"]+"_SMOKE_DONE*.zip"))
        with ZipFile(ret) as z:
            prefix = "work/runs/"+task["id"]+"/"
            trace = list(csv.DictReader(read(z,prefix+"irq.csv").decode().splitlines()))
            deltas = re.findall(rb"N7_READ id=\d+ delta=(\d+)", read(z,prefix+"run.txt"))
            assert len(trace)==len(deltas)==5
            assert all(int(b["t0"])-int(a["t0"])==100000 for a,b in zip(trace,trace[1:]))
            for k in ("t4","t5_body","t6_resume"):
                print(task["id"], k, [int(t[k])-int(t["t0"]) for t in trace])
            print(task["id"],"Tread",list(map(int,deltas)))
        continue
    img = task["img"]
    raw = binary(new,"engine/table08/images/"+img)
    assert raw[task["park"]:task["park"]+4]==bytes.fromhex("6f000000")
    for idx,field,units,paper,rate in task["items"]:
        h=historic[idx-1]
        assert sha(raw)==h["固件SHA256"].lower()
        assert (img,units,paper,rate)==(h["镜像任务"],int(h["单位数"]),float(h["论文参考单位周期"]),h["论文性能"])
        value=int(h["历史样片总周期"])/units
        diff=100*(value/paper-1)
        rows.append([idx,h["程序"],img,field,units,paper,rate,round(value,6),round(diff,4),
                     "按原镜像运行",sha(raw),len(raw),hex(task["park"])])
assert len(rows)==18
with (out/"表VIII_18项镜像核对.csv").open("w",encoding="utf-8-sig",newline="") as f:
    w=csv.writer(f)
    w.writerow(["项","程序","镜像","计时字段","单位总数","论文周期含qsort折算","论文性能","历史样片周期","历史样片周期偏差%","R5A配置","BIN_SHA256","BIN字节数","停止PC"])
    w.writerows(rows)
for ident,candidate in [("full_adp_A1","adp_A1_full80"),("full_crc_C2","crc_C2_full250")]:
    raw=(n8/"02_源码与构建"/candidate/(candidate+".bin")).read_bytes()
    assert all(sha(raw)!=r[10] for r in rows)
    assert raw==b"".join(struct.pack("<I",int(x,16)) for x in read(opt,"images/"+ident+".hex").split())
    task=next(t for t in json.loads(read(opt,"tasks_n8o1.json"))["tasks"] if t["id"]==ident)
    pc=int(task["park_hex"],16)
    assert raw[pc:pc+4]==bytes.fromhex("6f000000")
    print(ident,sha(raw),len(raw),hex(pc),"in N8O1 only")
for name in ("full_crc_C0","full_adp_A0","full_adp_A1","diag_crc_C2"):
    folder="04_XSim全量日志" if name.startswith("full") else "03_XSim诊断日志"
    log=(n8/folder/(name+"_run.txt")).read_text(encoding="utf8")
    assert "BENCH_END " in log
    v={k:int(val,16) for k,val in re.findall(r"\b([ME]\d+)=([a-f0-9A-F]{8})",log)}
    task=next(t for t in tasks if t["img"]==("FW01" if "crc" in name else "FW11"))
    if name.startswith("full"):
        assert all(v[k]==value for k,value in task["check"].items())
    else:
        assert v["M4"]==2 and v["M5"]==0x185c187e
    for idx,field,units,paper,rate in task["items"]:
        actual=v[field]/(v["M2"]*v["M4"])
        speed=(16 if idx==1 else 16000)/actual
        target=float(re.match(r"[0-9.]+",rate)[0])
        print(name,idx,field,v[field],actual,100*(actual/paper-1),speed,100*(speed/target-1))
