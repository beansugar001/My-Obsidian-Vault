from pathlib import Path
import hashlib, json, re, shutil, zipfile, csv

here = Path(__file__).resolve().parent
src = here/"CY63300_P15N_SERVER_R4"
out = here/"delivery"
out.mkdir(exist_ok=True)
all_tasks = json.loads((src/"config/tasks.json").read_text(encoding="utf8"))["tasks"]
roles = {
    "A": ("服务器",4,{"T07S":"表 VII 防护组 10 万次中断","T07B":"表 VII 基线组 10 万次中断","T08":"表 VIII 全部 14 个镜像、18 项性能指标"}),
    "L": ("本机",1,{"T10":"表 X 正常隔离队列 1 万轮","T12":"表 XII 四档容量 16 个首笔、4 个查询","T09":"表 IX 三份 ELF 静态分析"}),
    "B": ("同学二",2,{"T04":"表 IV 十行共 16 项","T14":"表 XIV 33 个缓存和工作集组合"})
}
mapping={"IV":"T04","VIII":"T08","IX":"T09","X":"T10","XII":"T12","XIV":"T14"}
for t in all_tasks:
    if t["mode"]=="hw_synth":
        continue
    t["group"]=("T07B" if t["base"] else "T07S") if t["table"]=="VII" else mapping[t["table"]]
    t.setdefault("smoke",False)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def replace(s,old,new):
    assert old in s,old
    return s.replace(old,new)

def runner():
    s=(src/"engine/common/runner.py").read_text(encoding="utf8").split("def save_state")[0]
    s=s[s.index("import argparse"):]
    s=replace(s,"import argparse, concurrent.futures, ","import ")
    s=replace(s,"import collector\n","")
    s=replace(s,"STATE_LOCK = threading.Lock()\n","")
    s=s[:s.index('        if mode == "hw_synth":')]+s[s.index('        if mode == "bench":'):]
    s=replace(s,"TEMP=str(temp_dir), TMP=str(temp_dir)","TEMP=str(temp_dir), TMP=str(temp_dir), TMPDIR=str(temp_dir)")
    s=replace(s,'sdir = work_dir / "snapshots" / f"{top}_{skey}"','sdir = work_dir')
    s=replace(s,'ensure_snapshot(tools, work_dir, tb_rel, top, defs, temp_dir)','ensure_snapshot(tools, run_dir, tb_rel, top, defs, temp_dir)')
    s=replace(s,'sdir = ensure_snapshot','ensure_snapshot')
    s=replace(s,'["SNAP", "-xsimdir", (sdir / "xsim.dir").as_posix()]','["SNAP"]')
    s=replace(s,'with get_snap_lock(skey):','with get_snap_lock(str(sdir)):')
    s=replace(s,'return {"status": "FAIL", "func_pass": False, "wall_sec": dt, "log_rel": f"runs/{tid}/run.txt", "note": "XSim error/timeout"}',
              '''error = re.search(r"(?im)^(?:ERROR:|Fatal:|SIM_TIMEOUT|SIM_FAIL|UNEXPECTED_FAULT|ABORT:|Unexpected option).*", txt)
            raise RuntimeError(error.group(0)[:200] if error else f"XSim exit {rc}")''')
    s=replace(s,'srv_cfg.get("task_timeout_sec", 86400)','srv_cfg["task_timeout_sec"]')
    s=replace(s,'return {"status": "SKIPPED",','return {"status": "FAIL",')
    s=replace(s,'        if mode == "bench":\n            res =',r'''        args_seen = re.findall(r"-testplusarg\s+([^\s]+)",txt)
        if sorted(args_seen) != sorted(plus):
            raise ValueError(f"XSim runtime arguments differ from go.f: {args_seen}")
        if mode == "bench":
            res =''')
    s=replace(s,'            res = validators.validate_fifo(txt, eps)',r'''            if txt.count("SIM_PASS ") != eps or txt.splitlines().count("N_DONE") != 1:
                raise ValueError("Wrong number of complete FIFO episodes")
            res = validators.validate_fifo(txt, eps)''')
    s=replace(s,'            res = validators.validate_irq(txt, n_irqs, task.get("paper_p99"))',r'''            res = validators.validate_irq(txt, n_irqs, task.get("paper_p99"))
            if res["status"] == "PASS":
                import csv
                with (run_dir/"irq.csv").open(encoding="ascii") as fp:
                    rows = csv.DictReader(fp)
                    for i in range(1,n_irqs+1):
                        entry = next(rows,None)
                        if not entry or int(entry["irq_id"]) != i:
                            raise ValueError("Missing or unordered irq.csv trace")
                    if next(rows,None) is not None:
                        raise ValueError("Extra IRQ records")
                if int(res["details"]["summary"]["ring_ovf"]) != 0:
                    raise ValueError("Ring overflow")''')
    return s

def collect(role):
    s=(src/"engine/common/collector.py").read_text(encoding="utf8").split('def verify_return_zip')[0]
    s=s[s.index('import argparse'):]
    s=replace(s,'    rows = []','    group = work_subdir.split("/")[0]\n    active_tasks = [t for t in active_tasks if t["group"] == group]\n    rows = []')
    s=s[:s.index('    if not is_smoke:')]+s[s.index('    if cnt["FAIL"]'):]
    s=replace(s,"if t4_rows:",'if group=="T04" and t4_rows:')
    s=replace(s,'P15N_R4_',f'P15N_R5_{role}_'+'{group}_')
    s=replace(s,'CY63300_P15N_SERVER_R4",',f'CY63300_P15N_R5_{role}", "group":group, "input_sha256":state["inputs"],')
    s=replace(s,'"%Y%m%d_%H%M%S"','"%Y%m%d_%H%M%S_%f"')
    s=replace(s,'    if work_dir.exists():','    payloads.append(("inputs.txt",(ROOT/"SHA256SUMS.txt").read_bytes()))\n    if work_dir.exists():')
    s=replace(s,'        os.replace(tmp_path, zpath)','''        with zipfile.ZipFile(tmp_path) as test:
            for record in sha_lines:
                expected, rel = record.split("  ",1)
                if sha256_bytes(test.read(f"{prefix}/{rel}")) != expected:
                    raise ValueError("RETURN verification failed "+rel)
        os.replace(tmp_path, zpath)''')
    return s

def package(role):
    title,workers,groups=roles[role]
    root=here/"stage"/("R5"+role)
    subset=[t for t in all_tasks if t.get("group") in groups]
    def put(path,data):
        target=root/path
        target.parent.mkdir(parents=True,exist_ok=True)
        if isinstance(data,bytes):
            target.write_bytes(data)
        else:
            target.write_bytes(data.encode("utf8"))
    def write_json(path,data):
        put(path,json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    for name in ["engine/common","engine/firmware","engine/rtl","manifests"]+["engine/table"+g[1:3] for g in groups]:
        for f in (src/name).rglob("*"):
            if f.is_file() and f.suffix!=".pyc":
                put(f.relative_to(src),f.read_bytes())
    if role=="L":
        for f in [t for t in subset if t["mode"]=="offline_t9"][0]["elves"]:
            put(f,(src/f).read_bytes())
        for f in (here/"t10").glob("*"):
            put("engine/table10/"+("prebuilt/" if f.suffix not in (".txt",".c") else "")+f.name,f.read_bytes())
    put("engine/common/runner.py",runner())
    put("engine/common/collector.py",collect(role))
    put("engine/common/dispatch.py",(here/"dispatch.py").read_bytes())
    conf=json.loads((src/"config/server.json").read_text(encoding="utf8"))
    conf.update(package_version="P15N_R5"+role,role=role,groups=groups,max_workers=workers,task_timeout_sec=None)
    write_json("config/server.json",conf)
    write_json("config/tasks.json",dict(total_tasks=len(subset),tasks=subset))
    put("docs/计量方法.md",(src/"docs/计量方法.md").read_text(encoding="utf8").replace("（R4）","（R5 沿用 R4 计量）"))
    for mode,entry in zip(["start","smoke","recover","collect","status"],["01_START","02_SMOKE","03_RECOVER","04_COLLECT","05_STATUS"]):
        cmd=(src/(entry+".cmd")).read_text(encoding="utf8").replace("runner.py","dispatch.py").replace("-B ","-u -B ")
        cmd=cmd.replace("exit /b", 'if not defined R5_BATCH pause\nexit /b')
        put(entry+".cmd",cmd.replace("\n","\r\n"))
        sh=(src/(entry+".sh")).read_text(encoding="utf8").replace("runner.py","dispatch.py").replace("-B ","-u -B ")
        put(entry+".sh",sh)
    put("00_先读我.txt",f"R5{role} · {title} · {len(subset)} 项\n" +
        "\n".join(f"{g}  {desc}" for g,desc in groups.items())+
        f"\n本包默认总并发上限 {workers}。\n\n"+(here/"instructions.txt").read_text(encoding="utf8"))
    put("docs/零基础手动Vivado仿真.md",(here/"manual.md").read_bytes())
    put("docs/任务清单.md","|组|正式任务 ID|前置冒烟|\n|---|---|---|\n"+"".join(
        f"|{t['group']}|{t['id']}|{'是' if t['smoke'] else '—'}|\n" for t in subset))
    files=sorted(p for p in root.rglob("*") if p.is_file() and p.name!="SHA256SUMS.txt")
    put("SHA256SUMS.txt","".join(f"{sha(p)}  {p.relative_to(root).as_posix()}\n" for p in files))
    archive=out/f"R5{role}_{title}.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for p in files+[root/"SHA256SUMS.txt"]:
            z.write(p,p.relative_to(root.parent).as_posix())
    print(archive,sha(archive),len(subset),sum(t["smoke"] for t in subset))
    return subset

selected=[]
for role in roles:
    selected.extend(package(role))
assert len(set(t["id"] for t in selected))==len(selected)==87
assert {t["id"] for t in all_tasks if t['mode']!='hw_synth'}=={t["id"] for t in selected}
with (out/"任务分工.csv").open("w",encoding="utf-8-sig",newline="") as fp:
    w=csv.writer(fp)
    w.writerow(["包","组","任务ID","表","模式","前置冒烟","正式任务"])
    for t in all_tasks:
        role=next((r for r in roles if t.get("group") in roles[r][2]),"")
        w.writerow([role,t.get("group",""),t["id"],t["table"],t["mode"],int(bool(t["smoke"])), "是" if role else "原版可选硬件实现，关闭"])
