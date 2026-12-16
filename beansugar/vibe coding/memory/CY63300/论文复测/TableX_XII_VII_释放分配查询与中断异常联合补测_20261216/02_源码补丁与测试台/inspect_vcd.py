import sys
from pathlib import Path

p = Path(sys.argv[1])
t0 = int(sys.argv[2])
t1 = int(sys.argv[3])
lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
sym2name = {}
for l in lines:
    if l.startswith("$var"):
        parts = l.split()
        sym2name[parts[3]] = parts[4]
    elif l.startswith("$enddefinitions"):
        break
vals = {}
t = 0
for l in lines:
    if l.startswith("#"):
        t = int(l[1:])
        if t0 <= t <= t1 and (t % 10000 == 5000):
            pc = vals.get("ie_inst_addr_o", "?")
            irq = vals.get("timer_irq", "?")
            tcu = vals.get("tcu_illegal_op", "?")
            flt = vals.get("fault_now", "?")
            mc = vals.get("mcause", "?")
            ms = vals.get("mstatus", "?")
            ca = vals.get("clint_int_assert_o", "?")
            frz = vals.get("freeze", "?")
            print(f"cyc={t//10000:4d} ex_pc={pc:6s} frz={frz} irq={irq} ca={ca} tcu={tcu} flt={flt} mc={mc} ms={ms}")
    elif l and l[0] in "01xz":
        vals[sym2name.get(l[1:], l[1:])] = l[0]
    elif l.startswith("b"):
        v, s = l[1:].split()
        vals[sym2name.get(s, s)] = hex(int(v, 2)) if "x" not in v and "z" not in v else v
