"""Read-only verification of the extracted R5 distribution and smoke returns."""
from pathlib import Path
import csv
import hashlib
import io
import json
import re
import sys
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Use Python without -O")
root=Path(sys.argv[1])
distribution=Path(sys.argv[2])
ids=set()
seen=set()
screens=0
digest=lambda data:hashlib.sha256(data).hexdigest()

for pkg in sorted(distribution.glob("R5*.zip")):
    role=pkg.stem.split("_")[0]
    folder=root/role
    with ZipFile(pkg) as z:
        assert z.testzip() is None
        for name in z.namelist():
            data=z.read(name)
            assert (root/name).read_bytes()==data
            if name.endswith(".py"):
                compile(data, name, 'exec')
            if name.endswith(".sh"):
                assert b"\r" not in data and b"dispatch.py" in data
    def read(rel):
        return (folder/rel).read_text(encoding="utf-8-sig")
    tasks=json.loads(read("config/tasks.json"))["tasks"]
    cfg=json.loads(read("config/server.json"))
    assert cfg["task_timeout_sec"] is None
    for t in tasks:
        assert t["id"] not in ids
        ids.add(t["id"])
        if t["mode"]=="offline_t9":
            assert all((folder/p).is_file() for p in t["elves"])
            continue
        table=t["group"][1:3]
        dirname="images" if table=="08" else "prebuilt"
        image=folder/"engine"/("table"+table)/dirname/t["img"]
        assert image.with_suffix(".hex").stat().st_size>0
        if t["smoke"] and t["mode"] in ("iv","lookup","mc"):
            assert image.with_name(t["img"]+"_sm.hex").is_file()
    print(role,digest(pkg.read_bytes()),len(tasks),"tasks", flush=True)
    for group in cfg["groups"]:
        paths=sorted((folder/"RETURN").glob("*_"+group+"_SMOKE_*.zip"))
        assert paths,group
        with ZipFile(paths[-1]) as z:
            assert z.testzip() is None
            prefix=z.namelist()[0].split("/")[0]+"/"
            def file(rel):
                return z.read(prefix+rel)
            manifest=file("SHA256SUMS.txt").decode().splitlines()
            assert len(manifest)+1 == len(z.namelist())
            for line in manifest:
                sha, rel=line.split("  ",1)
                assert digest(file(rel))==sha
            data=json.loads(file("summary.json"))
            assert data["group"]==group and data["overall_status"]=="DONE",data["rows"]
            assert data["input_sha256"]==digest(file("inputs.txt"))==digest((folder/"SHA256SUMS.txt").read_bytes())
            assert set(r["task_id"] for r in data["rows"])=={t["id"] for t in tasks if t["group"]==group and t["smoke"]}
            for r in data["rows"]:
                assert r["status"]=="PASS" and r["func_pass"] is True
                tid=r["task_id"]
                assert tid not in seen
                seen.add(tid)
                run="work/runs/"+tid+"/"
                log=file(run+"run.txt").decode(errors="replace")
                if group=="T09":
                    assert json.loads(file(run+"t9_static.json"))
                    continue
                args=lambda s:sorted(re.findall(r"-testplusarg\s+(\S+)",s))
                expected=args(file(run+"go.f").decode())
                assert expected and expected==args(log)
                assert "xsim v2022.2" in log and "xsim.dir/SNAP" in log
                assert (folder/"work"/group/"smoke"/"runs"/tid/"xsim.dir/SNAP").is_dir()
                screens+=1
                if group=="T10":
                    rows=list(csv.DictReader(io.StringIO(file(run+"ops.csv").decode())))
                    assert len(rows)==57 and log.count("SIM_PASS ")==3
                    for i in range(0,57,19):
                        assert rows[i]["addr"]==rows[i+18]["addr"]=="20000000"
                        assert (rows[i]["gen"],rows[i+18]["gen"])==("1","2")
                    assert log.count("faults=0 traps=0")==3
                    print("FIFO episodes=3 operations=57 fresh->reuse generation 1->2, faults=0")
                if group.startswith("T07"):
                    assert "target=5 req=5 resp=5 complete=5" in log
                print(" ",tid,"PASS",len(expected),"verified plusargs")
assert len(ids)==87 and len(seen)==16 and screens==15
assert ids=={r["任务ID"] for r in csv.DictReader((distribution/"任务分工.csv").open(encoding="utf-8-sig")) if r["正式任务"]=="是"}
print("PASS: 87 unique scheduled tasks, 8 groups, 15 XSim + 1 static smoke.")
