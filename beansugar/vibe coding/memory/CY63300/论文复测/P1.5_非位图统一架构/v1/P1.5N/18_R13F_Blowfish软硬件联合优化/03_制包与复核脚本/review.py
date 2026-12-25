"""Independent read-only check of R13F dispatch and returned evidence."""
import argparse
import csv
import hashlib
import io
import json
import re
import struct
import zipfile
from fractions import Fraction
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run this checker with assertions enabled")

VERSIONS = ("B0", "B1", "B2", "B3")
PAIRS = (("B0", "B1"), ("B0", "B2"), ("B1", "B3"), ("B2", "B3"))
CIPHER_SHA = {
    1: "a1107e6405d9158f0d2147d0e1c85baa9aced43741a818a18989396816b125d2",
    120: "4898f20c5dc4be4a6ddf2bbee5b466e6babe85d356d13c81882b63875e07ebc5",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked_reader(archive, root):
    names = archive.namelist()
    assert not archive.testzip() and len(names) == len(set(names))
    def read(name):
        return archive.read(root + "/" + name)
    files = {"SHA256SUMS.txt"}
    for line in read("SHA256SUMS.txt").decode().splitlines():
        digest, name = line.split("  ", 1)
        assert name not in files and sha(read(name)) == digest, name
        files.add(name)
    assert set(names) == {root + "/" + name for name in files}
    return read


def verify_run(read, stage, task, record, reference):
    key = task["id"]
    runs = 1 if stage == "smoke" else 120
    spec = task["diagnostic"] if runs == 1 else task
    extended = key in ("B2", "B3")
    assert task["idx"] == extended and record["status"] == "PASS" and record["func_pass"]
    def log(filename):
        name = f"runs/{key}/{filename}"
        data = read(f"work/{stage}/{name}")
        assert sha(data) == record["evidence"][name], name
        return data.decode(errors="replace")
    switches = log("x.f")
    assert "BASE_MODE" in switches and ("R13_IDX4=1" in switches) == extended
    assert log("compile.txt") and log("elab.txt") and log("e.f")
    text = log("run.txt")
    assert not re.search(r"^(ERROR:|Fatal:|SIM_TIMEOUT|SIM_FAIL|ABORT:)", text, re.M | re.I)
    assert text.count("BENCH_END ") == 1
    image = key + ("_diag" if runs == 1 else "")
    for command in (log("go.f"), text):
        rom, park, boot = re.findall(r"-testplusarg\s+(\S+)", command)
        assert rom.endswith(f"/images/{image}.hex") and boot == "BOOT=0"
        assert park == "PARK=%x" % task["park"] and "-runall" in command
    ops = runs * 262144 if extended else 0
    assert re.findall(r"^IDX4_OPS count=(\d+)", text, re.M) == [str(ops)]
    ram = struct.pack("<16384I", *(int(x, 16) for x in log("ram.txt").split()))
    assert ram[0x1400:0x5400] == reference
    for i, (word,) in enumerate(struct.iter_unpack("<I", ram[0x5400:0x9400])):
        assert word == (0x13572468 ^ (i * 0x01020304)) & 0xffffffff
    registers = re.findall(r"\b([ME]\d+)=([\da-fA-F]{8})\b", text)
    values = {k: int(x, 16) for k, x in registers}
    assert len(values) == len(registers) == 32
    for tag, offset in (("M", 0xf000), ("E", 0xf100)):
        words = struct.unpack_from("<16I", ram, offset)
        assert words == tuple(values[tag + str(i)] for i in range(16))
    assert all(values[k] == v for k, v in spec["check"].items())
    assert values["M3"] == values["M4"] == values["E2"] == values["E6"] == runs
    assert values["E0"] > 0 and values["E4"] < values["E7"]
    assert all(values[f"M{i+3}"] == values[f"E{i}"] for i in (3,4,5))
    assert tuple(values[f"E{i}"] for i in range(10,14)) == struct.unpack("<4I", reference[:8]+reference[-8:])
    return values, ops


def replay(source, returned, diag_only=False):
    stages = ["smoke"] if diag_only else ["smoke", "formal"]
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(returned) as ret:
        a = checked_reader(src, "R13F")
        root, = {name.split("/")[0] for name in ret.namelist()}
        b = checked_reader(ret, root)
        assert a("SHA256SUMS.txt") == b("inputs.txt")
        assert a("config/server.json") == b("server.json") and a("build.json") == b("build.json")
        tasks = json.loads(b("tasks.json"))
        assert tasks == json.loads(a("config/tasks.json"))["tasks"]
        assert tuple(t["id"] for t in tasks) == VERSIONS
        assert sha(a("engine/table08/images/B0.bin")) == "954c57bb462b5b05a9205ddb0dfabe6edeb33f66b0f69b0510b9635b62671da6"
        summary = json.loads(b("summary.json"))
        assert summary["package"] == "R13F" and not summary["error"]
        assert summary["status"] == ("SMOKE_ONLY" if diag_only else "FULL_DONE"), summary["status"]
        assert summary["input_sha256"] == sha(b("inputs.txt"))
        def table(name):
            return list(csv.DictReader(io.StringIO(b(name + ".csv").decode("utf-8-sig"))))
        items = table("metrics")
        comparisons = table("comparison")
        assert len(summary["rows"]) == 4 * len(stages)
        assert len(items) == len(comparisons) == len(summary["comparison"]) == 8 * len(stages)
        print(returned.name, sha(returned.read_bytes()))
        for stage in stages:
            diag = stage == "smoke"
            runs = 1 if diag else 120
            scope = "DIAG" if diag else "FULL"
            reference = a(f"engine/common/ref/cipher_{runs}.bin")
            assert sha(reference) == CIPHER_SHA[runs]
            state = json.loads(b(f"work/{stage}/state.json"))
            assert state["inputs"] == summary["input_sha256"]
            totals = {}
            for task in tasks:
                key = task["id"]
                row, = [r for r in summary["rows"] if r["stage"] == stage and r["task"] == key]
                assert row["status"] == "PASS"
                record = state["tasks"][key]
                values, ops = verify_run(b, stage, task, record, reference)
                for direction, index, target, speed in (("enc",5,40,40), ("dec",9,42,38)):
                    item, = [r for r in items if r["scope"] == scope and r["task"] == key and r["direction"] == direction]
                    start, end, cycles = (values[f"E{i}"] for i in (index-2,index-1,index))
                    assert end - start == cycles > 0
                    assert [int(item[x]) for x in ("start","end","cycles","key_setup","idx_ops_both","units","rounds")] == [
                        start, end, cycles, values["E0"], ops, 16384*runs, runs]
                    assert item["core"] == ("IDX4" if ops else "RV32IM")
                    assert int(item["item"]) == (4 if direction=="enc" else 5)
                    value = Fraction(cycles, runs*16384)
                    rate = 16 / value
                    dc = 100*(value/target-1)
                    dr = 100*(rate/Fraction(speed,100)-1)
                    for field, actual in (("cyc_per_unit",value),("perf_16mhz",rate),("diff_pct",dc),("rate_diff_pct",dr)):
                        assert abs(Fraction(item[field])-actual) <= Fraction(1,10**6), field
                    hit = max(abs(dc),abs(dr)) <= 5
                    assert item["both_in5"] == ("" if diag else str(hit))
                    assert item["within_5pct"] == ("" if diag else str(abs(dc)<=5))
                    totals[key,direction] = cycles
                    print(stage,key,direction,cycles,ops,f"{float(value):.6f} {float(rate):.6f} {float(dc):+.3f}% {float(dr):+.3f}%")
            for left, right in PAIRS:
                for direction, label in (("enc","Blowfish加密"),("dec","Blowfish解密")):
                    entry, = [r for r in comparisons if (r["阶段"],r["项目"],r["对照"],r["实验"]) == (stage,label,left,right)]
                    x, y = totals[left,direction], totals[right,direction]
                    assert (int(entry["对照总周期"]), int(entry["实验总周期"]), int(entry["工作量"])) == (x,y,runs*16384)
                    assert abs(Fraction(entry["周期减少百分比"])-Fraction(100*(x-y),x)) <= Fraction(1,10**6)
        print("PASS", summary["status"])
        return items


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("returned", type=Path)
    parser.add_argument("--qa-only", action="store_true")
    args = parser.parse_args()
    replay(args.source, args.returned, args.qa_only)
