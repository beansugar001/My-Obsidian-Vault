"""R5. A group has its own preflight, results, recovery history and ZIP."""
import argparse
import concurrent.futures as futures
import json
import os
import re
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from runner import ROOT, execute_task, resolve_max_workers
import collector
import env_check

config = json.loads((ROOT / "config/server.json").read_text(encoding="utf8"))
groups = config["groups"]
tasks = json.loads((ROOT / "config/tasks.json").read_text(encoding="utf8"))["tasks"]
identity = collector.sha256_file(ROOT / "SHA256SUMS.txt")


def save(path, data):
    tmp = path.with_suffix(".new")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


@contextmanager
def exclusive(folder):
    folder.mkdir(exist_ok=True, parents=True)
    with (folder/"run.lock").open("a+b") as f:
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise RuntimeError(f"{folder.name} busy") from e
        yield


def load(folder):
    path = folder/"state.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf8"))
        if data.get("inputs") != identity:
            raise ValueError("Input version changed. Extract to a fresh directory.")
        return data
    return {"tasks": {}, "inputs": identity}


def valid(folder, record):
    if not record or record.get("status") != "PASS" or not record.get("evidence"):
        return False
    for name, expected in record["evidence"].items():
        path = folder / name
        if not path.is_file() or collector.sha256_file(path) != expected:
            return False
    return True


def check_saved(folder, state):
    for key, record in state["tasks"].items():
        if record.get("status") == "PASS" and not valid(folder, record):
            state["tasks"][key] = dict(status="FAIL",func_pass=False,note="Evidence changed or missing")


def status(group):
    for stage in ("smoke","formal"):
        folder = ROOT/"work"/group/stage
        state = load(folder)
        print(group, stage, {k:r["status"] for k,r in state["tasks"].items()})
        for tid, r in state["tasks"].items():
            if r["status"] != "INCOMPLETE":
                continue
            log = folder/"runs"/tid/"run.txt"
            if log.exists():
                with log.open("rb") as f:
                    f.seek(max(0,log.stat().st_size-65536))
                    lines = f.read().decode(errors="replace").splitlines()
                progress = [x for x in lines if x.startswith(("N7_READ ","N8_CYC ","SIM_PASS ","REGION_END "))]
                print(tid,"log idle seconds",int(time.time()-log.stat().st_mtime),
                      (progress or lines or ["starting"])[-1][:120])


def run_stage(group, selected, stage, mode, env, workers):
    smoke = stage == "smoke"
    folder = ROOT/"work"/group/stage
    folder.mkdir(parents=True, exist_ok=True)
    state = load(folder)
    state.update(group=group, mode=stage)
    check_saved(folder,state)
    if mode != "collect":
        state["env"] = dict(env, workers=workers)
        pending = {}
        for task in selected:
            tid = task["id"]
            last = state["tasks"].get(tid)
            if last and last["status"] == "PASS":
                print(group,stage,"checked, skipping",tid)
                continue
            previous = folder/"runs"/tid
            if previous.exists():
                archive = folder/"history"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                archive.mkdir(parents=True)
                previous.rename(archive/tid)
                save(archive/"prior.json",last)
            state["tasks"][tid] = dict(status="INCOMPLETE",func_pass=False,note="queued/running")
            pending[tid] = task
        save(folder/"state.json",state)
        with futures.ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = {pool.submit(execute_task,t,env["tools"],folder,smoke,config):tid
                    for tid,t in pending.items()}
            for job in futures.as_completed(jobs):
                tid = jobs[job]
                rec = job.result()
                rec["env"] = {k: env[k] for k in ("tools","os","python_version","timestamp")}
                rec["evidence"] = {f.relative_to(folder).as_posix():collector.sha256_file(f)
                                   for f in (folder/"runs"/tid).iterdir() if f.is_file()}
                state["tasks"][tid] = rec
                save(folder/"state.json",state)
                print(group,stage,tid,rec["status"],rec.get("note",""))
    save(folder/"state.json",state)
    collector.build_return_zip("SMOKE" if smoke else "FULL", f"{group}/{stage}")
    return all(state["tasks"].get(t["id"],{}).get("status") == "PASS" for t in selected)


def run_group(group, args, env, workers):
    folder = ROOT/"work"/group
    if args.mode == "status":
        status(group)
        return True
    with exclusive(folder):
        subset = [t for t in tasks if t["group"] == group]
        smoke = [t for t in subset if t["smoke"]]
        if args.mode == "collect":
            for stage in ("smoke","formal"):
                if (folder/stage/"state.json").exists():
                    run_stage(group,subset,stage,args.mode,env,workers)
            return True
        if not run_stage(group,smoke,"smoke",args.mode,env,workers):
            print(group,"smoke failed; formal blocked for this group")
            return False
        if args.mode == "smoke":
            return True
        selected = [t for t in subset if not args.task or args.task == t["id"]]
        return run_stage(group,selected,"formal",args.mode,env,workers)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode",required=True,choices=["start","smoke","recover","collect","status"])
    parser.add_argument("--group",choices=groups)
    parser.add_argument("--task",choices=[t["id"] for t in tasks])
    parser.add_argument("--max-workers",type=int)
    args = parser.parse_args()
    chosen = [args.group] if args.group else list(groups)
    if args.task:
        chosen = [t["group"] for t in tasks if t["id"]==args.task and t["group"] in chosen]
        if not chosen:
            parser.error("Task belongs to another group")
    env = env_check.collect_env_info()
    if not env["sha256_check"]["ok"]:
        raise SystemExit(str(env["sha256_check"]))
    if args.mode not in ("collect","status"):
        if not re.fullmatch(r"[a-zA-Z0-9_./:\\-]+",ROOT.as_posix()):
            raise SystemExit("Extract to a short ASCII path without spaces")
        if any(g!="T09" for g in chosen):
            for tool in ("xvlog","xelab","xsim"):
                if not env["tools"][tool] or not Path(env["tools"][tool]).is_file():
                    raise SystemExit("Set VIVADO_BIN. Missing "+tool)
    total = resolve_max_workers(config, args.max_workers)["effective_max_workers"]
    parallel = min(len(chosen),total) if config["role"]=="A" else 1
    width = total-parallel+1
    print("Groups",chosen,"concurrency cap",total,"mode",args.mode)
    ok = True
    with futures.ThreadPoolExecutor(max_workers=parallel) as pool:
        jobs = {pool.submit(run_group,g,args,env,width):g for g in chosen}
        for job in futures.as_completed(jobs):
            try:
                if not job.result():
                    ok = False
            except Exception as e:
                print(jobs[job],"ERROR:",repr(e))
                ok = False
    return 0 if ok else 3


if __name__=="__main__":
    sys.exit(main())
