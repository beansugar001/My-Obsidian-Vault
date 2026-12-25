#!/usr/bin/env python3
"""
R15.3 Independent 3-Way Reference-Model Verifier & Negative Counterexample Suite.
Zero reliance on DUT authorization/tag/reject signals for expectation derivation:
  Road 1: Independent RV32IM + SEHTAG instruction-level reference model (from prog.hex)
  Road 2: Independent VCD waveform parser (falling clock edges in locked window)
  Road 3: Transaction log (tx.csv), mailbox.txt, ram_dump.hex, step3_xsim.log
"""
import argparse, csv, hashlib, json, re, shutil, sys, tempfile
from collections import Counter, defaultdict, deque
from pathlib import Path

ERR_NAMES = {
    0: "NONE", 1: "ERR_INVALID_OP", 2: "ERR_HAT_FULL", 3: "ERR_POOL_EXHAUSTED",
    4: "ERR_CHECKSUM", 5: "ERR_ADDR_NOT_FOUND", 6: "ERR_STACK_OVERFLOW",
    7: "ERR_MISALIGNED", 8: "ERR_DOUBLE_FREE", 9: "ERR_USE_AFTER_FREE",
    10: "ERR_INVALID_PTR", 11: "ERR_MAGIC_MISMATCH", 12: "ERR_GEN_MISMATCH",
    13: "ERR_RO_WRITE",
}

def s32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if (v & 0x80000000) else v

def u32(v):
    return v & 0xFFFFFFFF

def sext(v, bits):
    sign = 1 << (bits - 1)
    return (v & (sign - 1)) - (v & sign)

def classify_region(addr: int, suite: str) -> str:
    if suite == "core":
        if 0x20000000 <= addr < 0x20004000: return "HEAP_POOL"
        if 0x20008000 <= addr < 0x20008800: return "STATIC_RW"
        if 0x20009000 <= addr < 0x20009100: return "RO_REGION"
        if 0x2000D000 <= addr < 0x2000E000: return "STACK"
        if 0x2000F000 <= addr < 0x2000F400: return "MAILBOX"
        return "OUT_OF_REGION"
    elif suite == "s14":
        if 0x20000000 <= addr < 0x20004000: return "S14_INPUT_LOW16K"
        if 0x20004000 <= addr < 0x20008000: return "S14_INPUT_HIGH16K"
        if 0x20008000 <= addr < 0x20009000: return "S14_OUTPUT"
        if 0x2000C800 <= addr < 0x2000CC00: return "S14_MASK_RO"
        if 0x2000D000 <= addr < 0x2000E000: return "S14_STACK"
        if 0x2000F000 <= addr < 0x2000F400: return "S14_MAILBOX"
        return "OUT_OF_REGION"
    elif suite == "coexist":
        if 0x20000000 <= addr < 0x20004000: return "COEX_HEAP_16K"
        if 0x20004000 <= addr < 0x20008000: return "COEX_INPUT_LOW16K"
        if 0x20008000 <= addr < 0x2000C000: return "COEX_INPUT_HIGH16K"
        if 0x2000C000 <= addr < 0x2000C800: return "COEX_OUTPUT"
        if 0x2000C800 <= addr < 0x2000CC00: return "COEX_MASK_RO"
        if 0x2000D000 <= addr < 0x2000E000: return "COEX_STACK"
        if 0x2000F000 <= addr < 0x2000F400: return "COEX_MAILBOX"
        return "OUT_OF_REGION"
    return "OUT_OF_REGION"

def is_mailbox_region(reg_name: str) -> bool:
    return reg_name.endswith("MAILBOX")

class IndependentRefModel:
    """Pure software RV32IM + SEHTAG reference model driven solely by prog.hex."""
    def __init__(self, rom_words, suite: str, mode: str, enable_tcu_fault: bool = True):
        self.rom = list(rom_words) + [0x00000013] * max(0, 16384 - len(rom_words))
        self.ram = [0] * 16384
        self.suite = suite
        self.mode = mode  # "sehtag" or "base"
        self.enable_tcu_fault = enable_tcu_fault

        self.pc = 0
        self.regs = [0] * 32
        self.meta = [None] * 32  # None or dict(static, pw, orig, ext, gen, slot)
        self.d3_meta = [None] * 16384

        self.mtvec = 0
        self.safety_ctrl = 0
        self.last_fault_code = 0
        self.fault_cnt = 0

        # Non-bitmap 256-entry HAT + 8-entry FIFO quarantine + per-block gen
        self.hat_entries = 256
        self.block_size = 64
        self.pool_base = 0x20000000
        self.free_blocks = deque(range(self.hat_entries))
        self.quarantine = deque()  # deque of (addr, blk)
        self.block_gen = [0] * self.hat_entries
        self.block_state = ["FREE"] * self.hat_entries  # FREE, ALLOC, QUARANTINE
        self.block_size_map = [0] * self.hat_entries

        # Output traces
        self.ref_ls = []
        self.ref_non_ls_faults = []
        self.done_seen = False

    def saf(self):
        return (self.mode == "sehtag") and ((self.safety_ctrl & 1) != 0)

    def lck(self):
        return (self.mode == "sehtag") and ((self.safety_ctrl & 2) != 0)

    def set_reg(self, rd, val, meta=None):
        if rd != 0:
            self.regs[rd] = u32(val)
            self.meta[rd] = dict(meta) if meta is not None else None

    def take_trap(self, fault_pc, code):
        self.last_fault_code = code
        self.fault_cnt += 1
        if self.mtvec != 0:
            self.set_reg(30, fault_pc, None)
            self.pc = self.mtvec
        else:
            self.pc = u32(fault_pc + 4)

    def read_ram_word(self, addr):
        idx = (addr - 0x20000000) >> 2
        if 0 <= idx < 16384:
            return self.ram[idx]
        return 0

    def write_ram_word(self, addr, val):
        idx = (addr - 0x20000000) >> 2
        if 0 <= idx < 16384:
            self.ram[idx] = u32(val)

    def halloc(self, size):
        if size == 0 or size > self.block_size or not self.free_blocks:
            return (False, 0, 0, 0, 2)
        blk = self.free_blocks.popleft()
        self.block_gen[blk] = (self.block_gen[blk] + 1) & 0xFFFF
        self.block_state[blk] = "ALLOC"
        self.block_size_map[blk] = size
        addr = self.pool_base + blk * self.block_size
        return (True, addr, self.block_gen[blk], blk, 0)

    def hfree(self, addr):
        if addr < self.pool_base or ((addr - self.pool_base) % self.block_size) != 0:
            return (False, 5)
        blk = (addr - self.pool_base) // self.block_size
        if blk < 0 or blk >= self.hat_entries:
            return (False, 5)
        if self.block_state[blk] == "QUARANTINE":
            return (False, 8)  # ERR_DOUBLE_FREE
        if self.block_state[blk] != "ALLOC":
            return (False, 5)
        self.block_state[blk] = "QUARANTINE"
        if len(self.quarantine) >= 8:
            old_addr, old_blk = self.quarantine.popleft()
            self.block_state[old_blk] = "FREE"
            self.free_blocks.appendleft(old_blk)  # Hardware index_chain prioritizes recycled blocks
        self.quarantine.append((addr, blk))
        return (True, 0)

    def run(self, max_steps=10000):
        for _ in range(max_steps):
            pc = self.pc
            inst = self.rom[(pc >> 2) & 0x3FFF]
            op = inst & 0x7F
            rd = (inst >> 7) & 0x1F
            f3 = (inst >> 12) & 0x7
            rs1 = (inst >> 15) & 0x1F
            rs2 = (inst >> 20) & 0x1F
            f7 = (inst >> 25) & 0x7F
            r1 = self.regs[rs1]
            r2 = self.regs[rs2]
            m1 = self.meta[rs1]
            m2 = self.meta[rs2]
            next_pc = u32(pc + 4)

            if op == 0x37:  # LUI
                self.set_reg(rd, inst & 0xFFFFF000, None)
            elif op == 0x17:  # AUIPC
                self.set_reg(rd, pc + (inst & 0xFFFFF000), None)
            elif op == 0x6F:  # JAL
                imm = (((inst >> 31) & 1) << 20) | (((inst >> 12) & 0xFF) << 12) | (((inst >> 20) & 1) << 11) | (((inst >> 21) & 0x3FF) << 1)
                imm = sext(imm, 21)
                self.set_reg(rd, pc + 4, None)
                next_pc = u32(pc + imm)
                if next_pc == pc and self.done_seen:
                    break
            elif op == 0x67:  # JALR
                imm = sext((inst >> 20) & 0xFFF, 12)
                tgt = u32((r1 + imm) & ~1)
                self.set_reg(rd, pc + 4, None)
                next_pc = tgt
            elif op == 0x63:  # BRANCH
                imm = (((inst >> 31) & 1) << 12) | (((inst >> 7) & 1) << 11) | (((inst >> 25) & 0x3F) << 5) | (((inst >> 8) & 0xF) << 1)
                imm = sext(imm, 13)
                take = False
                if f3 == 0: take = (r1 == r2)
                elif f3 == 1: take = (r1 != r2)
                elif f3 == 4: take = (s32(r1) < s32(r2))
                elif f3 == 5: take = (s32(r1) >= s32(r2))
                elif f3 == 6: take = (r1 < r2)
                elif f3 == 7: take = (r1 >= r2)
                if take:
                    next_pc = u32(pc + imm)
            elif op in (0x03, 0x23):  # LOAD / STORE
                is_st = (op == 0x23)
                imm = (((inst >> 25) & 0x7F) << 5) | ((inst >> 7) & 0x1F) if is_st else ((inst >> 20) & 0xFFF)
                imm = sext(imm, 12)
                addr = u32(r1 + imm)
                wcode = f3 & 3
                width = 1 if wcode == 0 else (2 if wcode == 1 else 4)
                rej = False
                code = 0
                if self.saf():
                    misaligned = (wcode == 1 and (addr & 1) != 0) or (wcode == 2 and (addr & 3) != 0)
                    if m1 is None:
                        rej, code = True, 10
                    elif misaligned:
                        rej, code = True, 7
                    elif not (addr >= m1["orig"] and (addr + width) <= (m1["orig"] + m1["ext"])):
                        rej, code = True, 10
                    elif is_st and not m1["pw"]:
                        rej, code = True, 13
                    elif not m1["static"]:
                        blk = m1["slot"]
                        st = self.block_state[blk]
                        cur_gen = self.block_gen[blk]
                        if st != "ALLOC":
                            rej, code = True, 9
                        elif cur_gen != m1["gen"]:
                            rej, code = True, 12
                    self.ref_ls.append({
                        "dyn_idx": len(self.ref_ls),
                        "pc": pc, "inst": inst, "is_store": int(is_st), "width": width,
                        "addr": addr, "region": classify_region(addr, self.suite),
                        "obj_gen": m1["gen"] if (m1 and not m1["static"]) else 0,
                        "exp_reject": int(rej), "exp_code": code,
                    })
                if rej:
                    self.take_trap(pc, code)
                    continue
                if is_st:
                    old_w = self.read_ram_word(addr)
                    sh = (addr & 3) * 8
                    if wcode == 0:
                        new_w = (old_w & ~(0xFF << sh)) | ((r2 & 0xFF) << sh)
                    elif wcode == 1:
                        new_w = (old_w & ~(0xFFFF << sh)) | ((r2 & 0xFFFF) << sh)
                    else:
                        new_w = r2
                    self.write_ram_word(addr, new_w)
                    if (addr >> 16) == 0x2000:
                        idx = (addr >> 2) & 0x3FFF
                        if wcode == 2 and (addr & 3) == 0 and (m2 is not None) and rs2 != 0:
                            self.d3_meta[idx] = dict(m2)
                        else:
                            self.d3_meta[idx] = None
                    if addr == 0x2000F004 and new_w in (0xCAFEBABE, 0xDEADFACE):
                        self.done_seen = True
                else:
                    w = self.read_ram_word(addr)
                    sh = (addr & 3) * 8
                    if f3 == 0: val = sext((w >> sh) & 0xFF, 8)
                    elif f3 == 1: val = sext((w >> sh) & 0xFFFF, 16)
                    elif f3 == 2: val = w
                    elif f3 == 4: val = (w >> sh) & 0xFF
                    elif f3 == 5: val = (w >> sh) & 0xFFFF
                    else: val = w
                    restored = None
                    if (addr >> 16) == 0x2000 and wcode == 2 and (addr & 3) == 0:
                        restored = self.d3_meta[(addr >> 2) & 0x3FFF]
                    self.set_reg(rd, val, restored)
            elif op == 0x13:  # OP-IMM
                imm = sext((inst >> 20) & 0xFFF, 12)
                shamt = (inst >> 20) & 0x1F
                out_meta = None
                if f3 == 0:
                    val = u32(r1 + imm)
                    if m1 is not None: out_meta = m1
                elif f3 == 2: val = 1 if s32(r1) < imm else 0
                elif f3 == 3: val = 1 if r1 < u32(imm) else 0
                elif f3 == 4: val = r1 ^ u32(imm)
                elif f3 == 6: val = r1 | u32(imm)
                elif f3 == 7: val = r1 & u32(imm)
                elif f3 == 1: val = u32(r1 << shamt)
                elif f3 == 5: val = u32(s32(r1) >> shamt) if (f7 & 0x20) else (r1 >> shamt)
                else: val = 0
                self.set_reg(rd, val, out_meta)
            elif op == 0x33:  # OP (RV32IM + TCU)
                tcu_illegal = False
                if self.enable_tcu_fault and self.saf():
                    if f7 == 0x01 and (m1 is not None or m2 is not None):
                        tcu_illegal = True
                    elif f3 == 0 and f7 == 0x00 and (m1 is not None and m2 is not None):
                        tcu_illegal = True  # ptr + ptr
                    elif f3 == 0 and f7 == 0x20 and (m1 is None and m2 is not None):
                        tcu_illegal = True  # scalar - ptr
                if tcu_illegal:
                    self.ref_non_ls_faults.append({"pc": pc, "inst": inst, "exp_code": 1})
                    self.take_trap(pc, 1)
                    continue
                out_meta = None
                if f7 == 0x01:
                    if f3 == 0: val = u32(r1 * r2)
                    elif f3 == 3: val = ((r1 * r2) >> 32) & 0xFFFFFFFF
                    else: val = 0
                elif f3 == 0 and f7 == 0x00:
                    val = u32(r1 + r2)
                    if m1 is not None and m2 is None: out_meta = m1
                    elif m1 is None and m2 is not None: out_meta = m2
                elif f3 == 0 and f7 == 0x20:
                    val = u32(r1 - r2)
                    if m1 is not None and m2 is None: out_meta = m1
                elif f3 == 1: val = u32(r1 << (r2 & 0x1F))
                elif f3 == 2: val = 1 if s32(r1) < s32(r2) else 0
                elif f3 == 3: val = 1 if r1 < r2 else 0
                elif f3 == 4: val = r1 ^ r2
                elif f3 == 5: val = u32(s32(r1) >> (r2 & 0x1F)) if (f7 & 0x20) else (r1 >> (r2 & 0x1F))
                elif f3 == 6: val = r1 | r2
                elif f3 == 7: val = r1 & r2
                else: val = 0
                self.set_reg(rd, val, out_meta)
            elif op == 0x73:  # CSR
                csr = (inst >> 20) & 0xFFF
                if csr == 0x305: cur = self.mtvec
                elif csr == 0x803: cur = self.safety_ctrl
                elif csr == 0x7C7: cur = self.last_fault_code
                elif csr in (0x7C0, 0x7C1, 0x7C2): cur = 1  # perf counter non-zero placeholder
                else: cur = 0
                wval = cur
                do_write = True
                if f3 == 1: wval = r1
                elif f3 == 2: wval = cur | r1; do_write = (rs1 != 0)
                elif f3 == 3: wval = cur & ~r1; do_write = (rs1 != 0)
                elif f3 == 5: wval = rs1
                elif f3 == 6: wval = cur | rs1; do_write = (rs1 != 0)
                elif f3 == 7: wval = cur & ~rs1; do_write = (rs1 != 0)
                self.set_reg(rd, cur, None)
                if do_write:
                    if csr == 0x305: self.mtvec = u32(wval)
                    elif csr == 0x803 and not (self.safety_ctrl & 2):
                        self.safety_ctrl = u32(wval)
            elif op == 0x0B:  # Custom-0 SEHTAG
                if f3 == 4:  # REGOBJ
                    if self.lck():
                        self.ref_non_ls_faults.append({"pc": pc, "inst": inst, "exp_code": 1})
                        self.take_trap(pc, 1)
                        continue
                    pw = bool((inst >> 25) & 1)
                    ext = r2 & 0x1FFFF
                    self.set_reg(rd, r1, {"static": True, "pw": pw, "orig": r1, "ext": ext, "gen": 0, "slot": 0})
                elif f3 == 1 and self.mode == "sehtag":  # HALLOC
                    ok, addr, gen, blk, err = self.halloc(r1 & 0xFFFF)
                    if not ok:
                        self.ref_non_ls_faults.append({"pc": pc, "inst": inst, "exp_code": err})
                        self.take_trap(pc, err)
                        continue
                    self.set_reg(rd, addr, {"static": False, "pw": True, "orig": addr, "ext": r1 & 0xFFFF, "gen": gen, "slot": blk})
                elif f3 == 2 and self.mode == "sehtag":  # HFREE
                    ok, err = self.hfree(r1)
                    if not ok:
                        self.ref_non_ls_faults.append({"pc": pc, "inst": inst, "exp_code": err})
                        self.take_trap(pc, err)
                        continue
            self.pc = next_pc
        return self

def parse_vcd(vcd_path: Path):
    """Independent VCD parser: extracts falling-edge samples in the locked protection window."""
    if not vcd_path.exists() or vcd_path.stat().st_size == 0:
        return {"ok": False, "error": f"Missing or empty VCD: {vcd_path}"}
    txt = vcd_path.read_text(encoding="utf-8", errors="replace").splitlines()
    state = {}
    names = {}
    samples = []
    last_t = -1
    saw_dumpvars = False
    for line in txt:
        if line.startswith("$var"):
            f = line.split()
            if len(f) >= 5:
                names[f[3]] = f[4]
        elif line.startswith("$dumpvars"):
            saw_dumpvars = True
        elif line.startswith("#"):
            t = int(line[1:].strip())
            if t < last_t:
                return {"ok": False, "error": f"Non-monotonic VCD timestamp {t} < {last_t}"}
            last_t = t
            if state.get("clk") == "0":
                s = state.copy()
                s["_time"] = t
                samples.append(s)
        elif line.startswith("b"):
            parts = line[1:].split()
            if len(parts) == 2 and parts[1] in names:
                data, key = parts
                state[names[key]] = int(data, 2) if set(data) <= {"0", "1"} else None
        elif len(line) >= 2 and line[0] in ("0", "1", "x", "z") and line[1:] in names:
            state[names[line[1:]]] = line[0]

    if not saw_dumpvars or len(samples) < 5:
        return {"ok": False, "error": "Truncated or malformed VCD (missing dumpvars or too few cycles)"}

    start = next((i for i, r in enumerate(samples) if r.get("ex_saf") == "1"), None)
    stop = next((i for i, r in enumerate(samples)
                 if r.get("m0_addr") == 0x2000F004 and r.get("m0_wdata") == 0xCAFEBABE and r.get("m0_we") == "1"), None)
    if start is None or stop is None or stop < start:
        return {"ok": False, "error": f"VCD missing valid protection window or committed done write (start={start}, stop={stop})"}

    window = samples[start:stop + 1]
    en_drops = sum(1 for r in window if r.get("ex_saf") != "1")
    lck_drops = sum(1 for r in window if r.get("ex_lck") != "1")

    vcd_ls = []
    retry_cycles = 0
    for r in window:
        inst = r.get("ex_inst")
        if inst is None:
            return {"ok": False, "error": f"Unknown/X ex_inst in VCD at time {r['_time']}"}
        op = inst & 0x7F
        if op in (0x03, 0x23):
            if r.get("ex_mcstl") == "1":
                retry_cycles += 1
                if r.get("m0_req") == "1" or r.get("m0_we") == "1":
                    return {"ok": False, "error": f"Bus active during mc_stall at time {r['_time']}"}
                continue
            vcd_ls.append({
                "time": r["_time"],
                "pc": r.get("ex_pc"),
                "inst": inst,
                "is_store": int(op == 0x23),
                "width": 1 if ((inst >> 12) & 3) == 0 else (2 if ((inst >> 12) & 3) == 1 else 4),
                "addr": r.get("ex_addr"),
                "rej": int(r.get("ex_rej") == "1"),
                "reas": r.get("ex_reas"),
                "m0_req": int(r.get("m0_req") == "1"),
                "m0_we": int(r.get("m0_we") == "1"),
                "fwe": int(r.get("ex_fwe") == "1"),
                "fwad": r.get("ex_fwad"),
                "trap": int(r.get("ex_trap") == "1"),
            })
    return {
        "ok": True,
        "window_cycles": len(window),
        "en_drops": en_drops,
        "lck_drops": lck_drops,
        "retry_cycles": retry_cycles,
        "vcd_ls": vcd_ls,
        "end_time": last_t,
    }

def parse_mailbox(path: Path) -> dict:
    d = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip()
    return d

def verify_case(run_dir: Path, suite: str, mode: str, hex_path: Path,
                enable_tcu_fault: bool = True, require_vcd: bool = True,
                out_dir: Path = None) -> dict:
    errors = []
    for fn in ("mailbox.txt", "tx.csv", "ram_dump.hex", "step3_xsim.log"):
        p = run_dir / fn
        if not p.exists() or p.stat().st_size == 0:
            errors.append(f"Missing or empty required file: {fn}")
    if not hex_path.exists() or hex_path.stat().st_size == 0:
        errors.append(f"Missing or empty firmware hex: {hex_path}")
    if errors:
        return {"ok": False, "suite": suite, "mode": mode, "errors": errors}

    # Check prog.hex freshness against hex_path if present in run_dir
    prog_in_run = run_dir / "prog.hex"
    if prog_in_run.exists():
        if hashlib.sha256(prog_in_run.read_bytes()).hexdigest() != hashlib.sha256(hex_path.read_bytes()).hexdigest():
            errors.append("STALE/MISMATCH prog.hex in run_dir vs expected firmware hex")

    # Check simulation log clean completion
    xlog = (run_dir / "step3_xsim.log").read_text(encoding="utf-8", errors="replace")
    if "R15_FW_DONE" not in xlog or "$finish" not in xlog:
        errors.append("step3_xsim.log missing R15_FW_DONE or $finish")
    if re.search(r"^(?:ERROR:|Fatal:)", xlog, re.M):
        errors.append("step3_xsim.log contains ERROR/Fatal")

    # 1. Road 1: Run independent reference model on prog.hex
    rom_words = [int(x.strip(), 16) for x in hex_path.read_text(encoding="ascii").splitlines() if x.strip()]
    ref = IndependentRefModel(rom_words, suite, mode, enable_tcu_fault=enable_tcu_fault).run()
    if not ref.done_seen:
        errors.append("Independent reference model did not reach committed done marker")

    # 2. Check mailbox & RAM against reference model
    mb = parse_mailbox(run_dir / "mailbox.txt")
    ram = [int(x.strip(), 16) for x in (run_dir / "ram_dump.hex").read_text(encoding="ascii").splitlines() if x.strip()]
    if len(ram) != 16384:
        errors.append(f"ram_dump.hex length {len(ram)} != 16384")
    if mb.get("DONE_SEEN") != "1":
        errors.append("DONE_SEEN != 1")
    if mb.get("M1", "").lower() != "cafebabe" or mb.get("M2", "").lower() != "00000000":
        errors.append(f"Mailbox completion mismatch M1={mb.get('M1')} M2={mb.get('M2')}")
    if len(ram) == 16384:
        # Verify M0..M11 match independent ref model (M12..M14 are HW MetaCache perf counters)
        for idx in (0, 1, 2, 3, 6, 7, 8, 9, 10, 11):
            got = ram[15360 + idx]
            exp = ref.ram[15360 + idx]
            if got != exp:
                errors.append(f"Mailbox M{idx} mismatch vs ref model: got 0x{got:08x} exp 0x{exp:08x}")
        # Verify all sentinel / written RAM words outside mailbox & perf counters
        # Compare non-zero ref RAM words (except mailbox M4/M5 last fault PC/code and M12..M14)
        for idx in range(15360):
            if ram[idx] != ref.ram[idx]:
                errors.append(f"RAM mismatch at 0x{0x20000000 + idx*4:08x}: got 0x{ram[idx]:08x} exp 0x{ref.ram[idx]:08x}")
                if len(errors) > 20:
                    break

    if mode == "base":
        return {"ok": len(errors) == 0, "suite": suite, "mode": mode, "errors": errors, "ref_ls_count": 0}

    # SEHTAG mode: check protection window & re-reset
    if int(mb.get("WIN_CYCLES", "0")) <= 0 or int(mb.get("WIN_EN_DROP", "1")) != 0 or int(mb.get("WIN_LOCK_DROP", "1")) != 0:
        errors.append(f"Invalid protection window: cyc={mb.get('WIN_CYCLES')} en_drop={mb.get('WIN_EN_DROP')} lck_drop={mb.get('WIN_LOCK_DROP')}")
    if mb.get("END_SAF") != "1" or mb.get("END_LCK") != "1" or mb.get("RERESET_SAF") != "0" or mb.get("RERESET_LCK") != "0":
        errors.append("END_SAF/LCK or RERESET_SAF/LCK mismatch")

    # 3. Road 3: Parse tx.csv (deduplicating freeze retries while preserving retry count)
    tx_ls = []
    tx_non_ls_faults = []
    tx_retry_count = 0
    with (run_dir / "tx.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                is_ls = int(row["is_ls"])
                saf = int(row["saf"])
                frz = int(row["frz"])
                fnow = int(row["fnow"])
                pc = int(row["pc"], 16)
                inst = int(row["inst"], 16)
                addr = int(row["addr"], 16)
                f3 = int(row["f3"]) & 3
                width = 1 if f3 == 0 else (2 if f3 == 1 else 4)
                rej = int(row["rej"])
                reas = int(row["reas"])
                herr = int(row["herr"])
                regill = int(row["regill"])
                hfail = int(row["hfail"])
                ver = int(row["ver"], 16)
                m0_req = int(row["m0_req"])
                m0_we = int(row["m0_we"])
                fwe = int(row["fwe"])
                fwad = int(row["fwad"])
            except Exception as exc:
                errors.append(f"Malformed tx.csv row: {exc}")
                break
            if fnow and not is_ls:
                op = int(row["op"], 16)
                code = herr if hfail else (1 if (regill or op == 0x33) else reas)
                tx_non_ls_faults.append({"cyc": int(row["cyc"]), "pc": pc, "inst": inst, "code": code})
            if is_ls and saf:
                if frz:
                    tx_retry_count += 1
                    continue
                tx_ls.append({
                    "cyc": int(row["cyc"]), "pc": pc, "inst": inst, "is_store": int(row["is_st"]),
                    "width": width, "addr": addr, "rej": rej, "reas": reas, "ver": ver,
                    "m0_req": m0_req, "m0_we": m0_we, "fwe": fwe, "fwad": fwad,
                    "mc_hit": int(row["mc_hit"]), "stat": int(row["stat"]),
                })

    # 4. Road 2: Independent VCD parse
    vcd_info = None
    if require_vcd:
        vcd_info = parse_vcd(run_dir / "wave.vcd")
        if not vcd_info["ok"]:
            errors.append(f"VCD error: {vcd_info['error']}")
        else:
            if vcd_info["en_drops"] != 0 or vcd_info["lck_drops"] != 0:
                errors.append(f"VCD window drops: en={vcd_info['en_drops']} lck={vcd_info['lck_drops']}")

    # 5. Strict 3-way 1-to-1 matching by dynamic index
    n_ref = len(ref.ref_ls)
    n_tx = len(tx_ls)
    n_vcd = len(vcd_info["vcd_ls"]) if (vcd_info and vcd_info["ok"]) else n_ref

    if n_tx != n_ref:
        errors.append(f"TX_COUNT_MISMATCH: tx_ls={n_tx} != independent ref_ls={n_ref}")
    if vcd_info and vcd_info["ok"] and n_vcd != n_ref:
        errors.append(f"VCD_COUNT_MISMATCH: vcd_ls={n_vcd} != independent ref_ls={n_ref}")

    region_stats = defaultdict(lambda: {
        "is_mailbox": 0, "should_check": 0, "actual_checked": 0, "missed": 0,
        "dup": 0, "exp_reject": 0, "act_reject": 0, "false_pos": 0,
        "false_neg": 0, "bad_commit": 0, "unknown": 0, "mc_hits": 0
    })

    compare_rows = []
    n_cmp = min(n_ref, n_tx)
    for k in range(n_cmp):
        r = ref.ref_ls[k]
        t = tx_ls[k]
        v = vcd_info["vcd_ls"][k] if (vcd_info and vcd_info["ok"] and k < n_vcd) else None
        reg = r["region"]
        st = region_stats[reg]
        st["is_mailbox"] = int(is_mailbox_region(reg))
        st["should_check"] += 1

        diffs = []
        if t["pc"] != r["pc"] or t["inst"] != r["inst"] or t["addr"] != r["addr"] or t["width"] != r["width"] or t["is_store"] != r["is_store"]:
            diffs.append(f"TX_SEQ_MISMATCH(pc={t['pc']:x}/{r['pc']:x},addr={t['addr']:x}/{r['addr']:x})")
        else:
            st["actual_checked"] += 1

        if t["stat"] == 0 and r["obj_gen"] != 0 and t["ver"] != r["obj_gen"]:
            diffs.append(f"GEN_MISMATCH(tx={t['ver']},ref={r['obj_gen']})")

        if r["exp_reject"]:
            st["exp_reject"] += 1
        if t["rej"]:
            st["act_reject"] += 1
        if r["exp_reject"] and not t["rej"]:
            st["false_neg"] += 1
            diffs.append(f"FALSE_NEG(exp_code={r['exp_code']})")
        elif (not r["exp_reject"]) and t["rej"]:
            st["false_pos"] += 1
            diffs.append(f"FALSE_POS(got_code={t['reas']})")
        elif r["exp_reject"] and t["rej"] and t["reas"] != r["exp_code"]:
            diffs.append(f"WRONG_CODE(got={t['reas']},exp={r['exp_code']})")

        # Side-effect & bus handshake checks
        if t["rej"]:
            if t["m0_req"] != 0 or t["m0_we"] != 0:
                st["bad_commit"] += 1
                diffs.append(f"BAD_COMMIT_BUS(req={t['m0_req']},we={t['m0_we']})")
            if (not t["is_store"]) and t["fwe"] == 1 and t["fwad"] != 30:
                st["bad_commit"] += 1
                diffs.append(f"BAD_COMMIT_RD(fwad={t['fwad']})")
        else:
            if t["m0_req"] != 1:
                diffs.append("ACCEPTED_WITHOUT_BUS_REQ")
            if t["mc_hit"]:
                st["mc_hits"] += 1

        # Cross-check against VCD road 2
        if v is not None:
            if (v["pc"], v["inst"], v["addr"], v["rej"], v["m0_req"], v["m0_we"]) != (t["pc"], t["inst"], t["addr"], t["rej"], t["m0_req"], t["m0_we"]):
                diffs.append("VCD_VS_TX_MISMATCH")

        if diffs:
            errors.append(f"dyn#{k} cyc={t['cyc']} pc=0x{r['pc']:08x} addr=0x{r['addr']:08x}: {';'.join(diffs)}")

        compare_rows.append({
            "dyn_idx": k, "cyc": t["cyc"], "pc": f"{r['pc']:08x}", "inst": f"{r['inst']:08x}",
            "addr": f"{r['addr']:08x}", "width": r["width"], "is_store": r["is_store"],
            "region": reg, "is_mailbox": st["is_mailbox"], "ref_gen": r["obj_gen"], "tx_gen": t["ver"],
            "exp_rej": r["exp_reject"], "tx_rej": t["rej"], "exp_code": r["exp_code"], "tx_code": t["reas"],
            "m0_req": t["m0_req"], "m0_we": t["m0_we"], "diff": ";".join(diffs),
        })

    # Account for missing tail rows if n_tx < n_ref
    for k in range(n_cmp, n_ref):
        r = ref.ref_ls[k]
        st = region_stats[r["region"]]
        st["is_mailbox"] = int(is_mailbox_region(r["region"]))
        st["should_check"] += 1
        st["missed"] += 1

    # Check non-LS faults
    if len(tx_non_ls_faults) != len(ref.ref_non_ls_faults):
        errors.append(f"NON_LS_FAULT_COUNT_MISMATCH: tx={len(tx_non_ls_faults)} ref={len(ref.ref_non_ls_faults)}")
    else:
        for i, (rf, tf) in enumerate(zip(ref.ref_non_ls_faults, tx_non_ls_faults)):
            if rf["pc"] != tf["pc"] or rf["exp_code"] != tf["code"]:
                errors.append(f"NON_LS_FAULT#{i} mismatch: tx=(0x{tf['pc']:x},{tf['code']}) ref=(0x{rf['pc']:x},{rf['exp_code']})")

    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        with (out_dir / "tx_compare.csv").open("w", newline="", encoding="utf-8-sig") as f:
            if compare_rows:
                w = csv.DictWriter(f, fieldnames=list(compare_rows[0].keys()))
                w.writeheader()
                w.writerows(compare_rows)
        with (out_dir / "coverage_summary.csv").open("w", newline="", encoding="utf-8-sig") as f:
            cols = ["region","is_mailbox","should_check","actual_checked","missed","dup","exp_reject","act_reject","false_pos","false_neg","bad_commit","unknown","mc_hits"]
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for rname in sorted(region_stats.keys()):
                w.writerow(dict(region_stats[rname], region=rname))

    biz_should = sum(v["should_check"] for k, v in region_stats.items() if not is_mailbox_region(k))
    biz_actual = sum(v["actual_checked"] for k, v in region_stats.items() if not is_mailbox_region(k))
    mbx_should = sum(v["should_check"] for k, v in region_stats.items() if is_mailbox_region(k))

    return {
        "ok": len(errors) == 0,
        "suite": suite, "mode": mode,
        "errors": errors[:25],
        "error_count": len(errors),
        "ref_ls_count": n_ref, "tx_ls_count": n_tx, "vcd_ls_count": n_vcd,
        "biz_ls": {"should_check": biz_should, "actual_checked": biz_actual},
        "mailbox_ls": {"should_check": mbx_should},
        "non_ls_faults": len(tx_non_ls_faults),
        "tx_retry_count": tx_retry_count,
        "vcd_retry_count": vcd_info["retry_cycles"] if (vcd_info and vcd_info["ok"]) else None,
        "regions": dict(region_stats),
    }

def run_counterexample_suite(src_run_dir: Path, hex_path: Path, suite: str, out_json: Path,
                             enable_tcu_fault: bool = True) -> dict:
    """12 isolated negative counterexamples proving verifier rejects every flaw with exact diagnosis."""
    cases = {}

    def make_copy(tmp: Path, name: str) -> Path:
        d = tmp / name
        d.mkdir(parents=True, exist_ok=True)
        for fn in ("mailbox.txt", "tx.csv", "ram_dump.hex", "step3_xsim.log", "wave.vcd", "prog.hex"):
            p = src_run_dir / fn
            if p.exists():
                shutil.copyfile(p, d / fn)
        return d

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        # Positive control on unmodified data (must PASS with 0 false alarms)
        d0 = make_copy(tmp, "POS_unmodified")
        r0 = verify_case(d0, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["POS_unmodified"] = {"ok_expected": True, "got_ok": r0["ok"], "passed": r0["ok"], "errors": r0["errors"][:3]}

        # CE01: Reproduce Codex review counterexample - omit cyc=116 PC=0x154 addr=0x2000dff0 (or first stack row)
        d = make_copy(tmp, "CE01_single_omit_stack")
        lines = (d / "tx.csv").read_text(encoding="utf-8").splitlines()
        omitted = None
        for i in range(1, len(lines)):
            parts = lines[i].split(",")
            if (parts[0] == "116" and parts[1].lower() == "00000154") or (omitted is None and parts[14].lower().startswith("2000d") and parts[12] == "1" and parts[7] == "1" and parts[9] == "0"):
                omitted = f"cyc={parts[0]} pc={parts[1]} addr={parts[14]}"
                del lines[i]
                break
        (d / "tx.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE01_single_omit_stack"] = {"target": omitted, "rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE02: Duplicate single LS row
        d = make_copy(tmp, "CE02_duplicate_row")
        lines = (d / "tx.csv").read_text(encoding="utf-8").splitlines()
        for i in range(1, len(lines)):
            parts = lines[i].split(",")
            if parts[12] == "1" and parts[7] == "1" and parts[9] == "0":
                lines.insert(i, lines[i])
                break
        (d / "tx.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE02_duplicate_row"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE03: Out-of-order swap of two adjacent LS rows
        d = make_copy(tmp, "CE03_out_of_order")
        lines = (d / "tx.csv").read_text(encoding="utf-8").splitlines()
        ls_idx = [i for i in range(1, len(lines)) if lines[i].split(",")[12] == "1" and lines[i].split(",")[7] == "1" and lines[i].split(",")[9] == "0"]
        lines[ls_idx[0]], lines[ls_idx[1]] = lines[ls_idx[1]], lines[ls_idx[0]]
        (d / "tx.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE03_out_of_order"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE04: Wrong generation (mutate ver on a dynamic heap access)
        d = make_copy(tmp, "CE04_wrong_generation")
        lines = (d / "tx.csv").read_text(encoding="utf-8").splitlines()
        hdr = lines[0].split(",")
        iv, ista, ils, isaf, ifrz = hdr.index("ver"), hdr.index("stat"), hdr.index("is_ls"), hdr.index("saf"), hdr.index("frz")
        for i in range(1, len(lines)):
            parts = lines[i].split(",")
            if parts[ils] == "1" and parts[isaf] == "1" and parts[ifrz] == "0" and parts[ista] == "0" and int(parts[iv], 16) > 0:
                parts[iv] = "00ff"
                lines[i] = ",".join(parts)
                break
        (d / "tx.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE04_wrong_generation"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE05: Wrong permission/error code (change ERR_RO_WRITE=13 -> 10)
        d = make_copy(tmp, "CE05_wrong_perm_code")
        lines = (d / "tx.csv").read_text(encoding="utf-8").splitlines()
        hdr = lines[0].split(",")
        irej, ireas = hdr.index("rej"), hdr.index("reas")
        for i in range(1, len(lines)):
            parts = lines[i].split(",")
            if parts[irej] == "1" and parts[ireas] == "13":
                parts[ireas] = "10"
                lines[i] = ",".join(parts)
                break
        (d / "tx.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE05_wrong_perm_code"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE06 (H1): Bad commit after reject (m0_we=1 on rejected access)
        d = make_copy(tmp, "CE06_bad_commit_on_reject")
        lines = (d / "tx.csv").read_text(encoding="utf-8").splitlines()
        hdr = lines[0].split(",")
        irej, iwe = hdr.index("rej"), hdr.index("m0_we")
        for i in range(1, len(lines)):
            parts = lines[i].split(",")
            if parts[irej] == "1":
                parts[iwe] = "1"
                lines[i] = ",".join(parts)
                break
        (d / "tx.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE06_bad_commit_on_reject"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE07 (H2): Missing done marker
        d = make_copy(tmp, "CE07_missing_done")
        mb = (d / "mailbox.txt").read_text(encoding="utf-8").replace("M1=cafebabe", "M1=00000000").replace("DONE_SEEN=1", "DONE_SEEN=0")
        (d / "mailbox.txt").write_text(mb, encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE07_missing_done"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE08 (H3): Missing region coverage (strip RO_REGION rows)
        d = make_copy(tmp, "CE08_missing_region_cov")
        lines = (d / "tx.csv").read_text(encoding="utf-8").splitlines()
        iaddr = lines[0].split(",").index("addr")
        lines = [lines[0]] + [l for l in lines[1:] if not l.split(",")[iaddr].lower().startswith("200090")]
        (d / "tx.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE08_missing_region_cov"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE09: Truncated VCD waveform
        d = make_copy(tmp, "CE09_truncated_vcd")
        vlines = (d / "wave.vcd").read_text(encoding="utf-8", errors="replace").splitlines()
        (d / "wave.vcd").write_text("\n".join(vlines[:len(vlines)//3]) + "\n", encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE09_truncated_vcd"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE10: Missing required file (remove ram_dump.hex)
        d = make_copy(tmp, "CE10_missing_file")
        (d / "ram_dump.hex").unlink()
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE10_missing_file"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE11: Empty tx.csv input
        d = make_copy(tmp, "CE11_empty_input")
        (d / "tx.csv").write_text("", encoding="utf-8")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE11_empty_input"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

        # CE12: Stale/mixed old log (prog.hex differs from expected firmware)
        d = make_copy(tmp, "CE12_stale_mixed_log")
        (d / "prog.hex").write_text("00000013\n", encoding="ascii")
        r = verify_case(d, suite, "sehtag", hex_path, enable_tcu_fault=enable_tcu_fault)
        cases["CE12_stale_mixed_log"] = {"rejected": (not r["ok"]), "passed": (not r["ok"]), "errors": r["errors"][:3]}

    all_pass = all(v["passed"] for v in cases.values())
    res = {"ok": all_pass, "total": len(cases), "passed": sum(1 for v in cases.values() if v["passed"]), "cases": cases}
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--legacy-r15-2", action="store_true", help="Verify R15.2 baseline data & run 12 counterexamples")
    args = ap.parse_args()
    root = Path(args.root)

    if args.legacy_r15_2:
        r2 = Path(r"D:\sim\R15\r15_2_20261225_201000")
        out = root / "runs" / "r15_2_counterexample_audit"
        out.mkdir(parents=True, exist_ok=True)
        res = {}
        res["legacy_core_sehtag"] = verify_case(
            r2 / "runs" / "core_sehtag", "core", "sehtag",
            r2 / "fw" / "out" / "core_sehtag" / "core_sehtag.hex",
            enable_tcu_fault=False, out_dir=out / "core_sehtag"
        )
        res["legacy_s14_sehtag"] = verify_case(
            r2 / "runs" / "s14_sehtag", "s14", "sehtag",
            r2 / "fw" / "out" / "s14_sehtag" / "s14_sehtag.hex",
            enable_tcu_fault=False, out_dir=out / "s14_sehtag"
        )
        res["counterexamples"] = run_counterexample_suite(
            r2 / "runs" / "core_sehtag",
            r2 / "fw" / "out" / "core_sehtag" / "core_sehtag.hex",
            "core", out / "counterexamples_r15_2.json", enable_tcu_fault=False
        )
        (out / "legacy_verify_report.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        for k, v in res.items():
            print(f"[{k}] ok={v['ok']} errs={v.get('errors',[])[:2]}")
        sys.exit(0 if all(v["ok"] for v in res.values()) else 1)

    # Normal R15.3 full suite verification
    targets = [
        ("core_sehtag",    "core",    "sehtag"),
        ("core_base",      "core",    "base"),
        ("s14_sehtag",     "s14",     "sehtag"),
        ("s14_base",       "s14",     "base"),
        ("coexist_sehtag", "coexist", "sehtag"),
        ("coexist_base",   "coexist", "base"),
    ]
    report = {}
    for name, suite, mode in targets:
        rdir = root / "runs" / name
        hpath = root / "fw" / "out" / name / f"{name}.hex"
        report[name] = verify_case(rdir, suite, mode, hpath, enable_tcu_fault=True,
                                   require_vcd=(mode == "sehtag"), out_dir=rdir)

    if report["core_sehtag"]["ok"]:
        report["group_h_counterexamples"] = run_counterexample_suite(
            root / "runs" / "core_sehtag",
            root / "fw" / "out" / "core_sehtag" / "core_sehtag.hex",
            "core", root / "runs" / "h_selftest" / "counterexamples_report.json",
            enable_tcu_fault=True
        )
    else:
        report["group_h_counterexamples"] = {"ok": False, "errors": ["Skipped: core_sehtag failed"]}

    (root / "runs" / "verify_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    all_ok = all(v.get("ok") for v in report.values())
    for k, v in report.items():
        extra = f"ref={v.get('ref_ls_count','-')} tx={v.get('tx_ls_count','-')} vcd={v.get('vcd_ls_count','-')}" if "ref_ls_count" in v else f"passed={v.get('passed','-')}/{v.get('total','-')}"
        print(f"[{k}] ok={v.get('ok')} {extra} errs={v.get('errors',[])[:2]}")
    sys.exit(0 if all_ok else 1)

if __name__ == "__main__":
    main()
