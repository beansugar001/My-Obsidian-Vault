"""
Phase 2: Independent Python Software Reference Model for SEHTAG Table X
(Quarantine Queue Saturation, FIFO Eviction, Memory Reuse, and Generation Check).

Rules & Explicit Assumptions:
1. Paper-specified (from archived Table X specs & quarantine_saturation.c):
   - FIFO quarantine queue depth = 8.
   - Freed objects enter MEM_QUARANTINE and CANNOT be reallocated while in quarantine.
   - When quarantine is full (count == 8), the next free (9th free) evicts the oldest
     FIFO head entry (A0), marking it reusable while keeping queue length == 8 (A1..A8).
   - Reallocation increments the 16-bit generation counter (gen) of the reused slot/object.
   - Old pointer handles carrying the stale generation (old_gen != current_gen) are rejected
     with ERR_GEN_MISMATCH (0xC) after address reuse; freed/quarantined handles fail with
     ERR_USE_AFTER_FREE (0x9); repeated free of already-freed/quarantined address fails with
     ERR_DOUBLE_FREE (0x8).
2. Explicit Experimental Assumptions (where paper omits micro-details, aligned to RTL for 1-to-1 diff):
   - Heap base = 0x20000000, block size = 256 B, 32-bit pool bitmap (matching RTL address mapping).
   - Lowest-index free pool block is selected on allocation (find_free_pool_block).
   - 4-entry recent-free cache (last_freed_addrs) has matching entries cleared upon legitimate
     reallocation of that address so legal re-free never false-positives as Double Free.
   - NOTE: Python execution time is NEVER converted to hardware clock cycles!
"""

import os
import csv
import json
from dataclasses import dataclass
from typing import List, Optional, Tuple

MEM_FREE = 0
MEM_ALLOC = 1
MEM_FREED = 2
MEM_QUARANTINE = 3

PTR_MAGIC = 0xA5
PTR_FREED_MAGIC = 0xDE

ERR_NONE = 0x0
ERR_HAT_FULL = 0x2
ERR_POOL_EXHAUSTED = 0x3
ERR_ADDR_NOT_FOUND = 0x5
ERR_DOUBLE_FREE = 0x8
ERR_USE_AFTER_FREE = 0x9
ERR_INVALID_PTR = 0xA
ERR_GEN_MISMATCH = 0xC


@dataclass
class HatEntry:
    addr: int = 0
    size: int = 0
    state: int = MEM_FREE
    tag: int = 0
    magic: int = 0
    gen: int = 0
    free_count: int = 0


@dataclass
class VersionedPtr:
    addr: int
    gen: int


class QuarantineReferenceModel:
    def __init__(self, hat_entries=256, q_depth=8, df_depth=4, pool_blocks=32,
                 heap_base=0x20000000, block_size=256):
        self.hat_entries = hat_entries
        self.q_depth = q_depth
        self.df_depth = df_depth
        self.pool_blocks = pool_blocks
        self.heap_base = heap_base
        self.block_size = block_size
        self.reset()

    def reset(self):
        self.hat: List[HatEntry] = [HatEntry() for _ in range(self.hat_entries)]
        self.pool_bitmap: int = 0
        self.q: List[int] = [0] * self.q_depth
        self.q_head: int = 0
        self.q_tail: int = 0
        self.q_count: int = 0
        self.last_freed: List[int] = [0] * self.df_depth
        self.last_freed_ptr: int = 0
        self.global_alloc_cnt: int = 0

    def _find_slot_by_addr(self, addr: int) -> int:
        if addr == 0:
            return -1
        for idx, e in enumerate(self.hat):
            if e.addr == addr:
                return idx
        return -1

    def _check_double_free(self, addr: int) -> bool:
        if addr == 0:
            return False
        if addr in self.last_freed:
            return True
        if addr in self.q:
            return True
        return False

    def halloc(self, size: int = 64, tag: int = 1) -> Tuple[bool, int, Optional[VersionedPtr], int]:
        # 1. Select lowest-index free pool block (quarantined blocks still have bitmap bit = 1!)
        blk = -1
        for b in range(self.pool_blocks):
            if ((self.pool_bitmap >> b) & 1) == 0:
                blk = b
                break
        if blk < 0:
            return False, ERR_POOL_EXHAUSTED, None, -1

        addr = self.heap_base + blk * self.block_size

        # 2. Reuse existing evicted HAT slot for this address if present (preserves per-object gen!),
        #    otherwise pick first MEM_FREE or MEM_FREED (never MEM_QUARANTINE!)
        slot = -1
        for idx, e in enumerate(self.hat):
            if e.addr == addr and e.state in (MEM_FREE, MEM_FREED):
                slot = idx
                break
        if slot < 0:
            for idx, e in enumerate(self.hat):
                if e.state in (MEM_FREE, MEM_FREED):
                    slot = idx
                    break
        if slot < 0:
            return False, ERR_HAT_FULL, None, -1

        self.pool_bitmap |= (1 << blk)
        self.global_alloc_cnt = (self.global_alloc_cnt + 1) & 0xFFFF
        e = self.hat[slot]
        e.addr = addr
        e.size = size
        e.state = MEM_ALLOC
        e.tag = tag
        e.magic = PTR_MAGIC
        e.gen = (e.gen + 1) & 0xFFFF
        e.free_count = 0

        # Clear stale entries in recent-free cache for this legitimately reallocated address
        for k in range(self.df_depth):
            if self.last_freed[k] == addr:
                self.last_freed[k] = 0

        return True, ERR_NONE, VersionedPtr(addr=addr, gen=e.gen), slot

    def hfree(self, addr: int) -> Tuple[bool, int, int]:
        if self._check_double_free(addr):
            return False, ERR_DOUBLE_FREE, self._find_slot_by_addr(addr)

        slot = self._find_slot_by_addr(addr)
        if slot < 0:
            return False, ERR_ADDR_NOT_FOUND, -1

        e = self.hat[slot]
        if e.state != MEM_ALLOC:
            return False, ERR_DOUBLE_FREE, slot

        # Transition object to MEM_QUARANTINE; KEEP pool_bitmap bit = 1 until evicted!
        e.state = MEM_QUARANTINE
        e.magic = PTR_FREED_MAGIC
        e.free_count = (e.free_count + 1) & 0xFFFF

        if self.q_count < self.q_depth:
            self.q[self.q_tail] = addr
            self.q_tail = (self.q_tail + 1) % self.q_depth
            self.q_count += 1
        else:
            # FIFO full: evict oldest head address, release its pool bit & mark HAT entry MEM_FREED
            evicted_addr = self.q[self.q_head]
            ev_slot = self._find_slot_by_addr(evicted_addr)
            if ev_slot >= 0:
                self.hat[ev_slot].state = MEM_FREED
                # Keep PTR_FREED_MAGIC and gen until actually reallocated (UAF still caught!)
            ev_blk = (evicted_addr - self.heap_base) // self.block_size
            if 0 <= ev_blk < self.pool_blocks:
                self.pool_bitmap &= ~(1 << ev_blk)
            self.q[self.q_tail] = addr
            self.q_tail = (self.q_tail + 1) % self.q_depth
            self.q_head = (self.q_head + 1) % self.q_depth

        self.last_freed[self.last_freed_ptr] = addr
        self.last_freed_ptr = (self.last_freed_ptr + 1) % self.df_depth
        return True, ERR_NONE, slot

    def validate_addr_only(self, addr: int) -> Tuple[bool, int, int]:
        slot = self._find_slot_by_addr(addr)
        if slot < 0:
            return False, ERR_INVALID_PTR, -1
        e = self.hat[slot]
        if e.magic == PTR_FREED_MAGIC or e.state in (MEM_FREED, MEM_QUARANTINE):
            return False, ERR_USE_AFTER_FREE, slot
        if e.state == MEM_ALLOC and e.magic == PTR_MAGIC:
            return True, ERR_NONE, slot
        return False, ERR_INVALID_PTR, slot

    def validate_versioned(self, ptr: VersionedPtr) -> Tuple[bool, int, int]:
        slot = self._find_slot_by_addr(ptr.addr)
        if slot < 0:
            return False, ERR_INVALID_PTR, -1
        e = self.hat[slot]
        if e.magic == PTR_FREED_MAGIC or e.state in (MEM_FREED, MEM_QUARANTINE):
            return False, ERR_USE_AFTER_FREE, slot
        if e.state == MEM_ALLOC and e.gen != ptr.gen:
            return False, ERR_GEN_MISMATCH, slot
        if e.state == MEM_ALLOC and e.magic == PTR_MAGIC and e.gen == ptr.gen:
            return True, ERR_NONE, slot
        return False, ERR_INVALID_PTR, slot


def run_identical_sequence():
    m = QuarantineReferenceModel()
    rows = []
    seq = 0
    checks = []

    def rec(exp, op, addr, ok, ec):
        nonlocal seq
        seq += 1
        slot = m._find_slot_by_addr(addr)
        e = m.hat[slot] if slot >= 0 else HatEntry()
        rows.append({
            'seq': seq, 'exp': exp, 'op': op,
            'addr': f'0x{addr:08x}', 'hat_slot': slot,
            'q_count': m.q_count, 'q_head': m.q_head, 'q_tail': m.q_tail,
            'q_raw_0_7': '|'.join(f'0x{x:08x}' for x in m.q),
            'obj_state': e.state, 'obj_gen': e.gen,
            'obj_magic': f'0x{e.magic:02x}',
            'pool_bitmap': f'0x{m.pool_bitmap:08x}',
            'valid': 1 if ok else 0, 'error': 0 if ok else 1,
            'err_code': f'0x{ec:x}'
        })

    def chk(name, cond):
        checks.append((name, bool(cond)))

    # EXP 1 + EXP 2
    m.reset()
    A: List[VersionedPtr] = []
    for _ in range(10):
        ok, ec, vp, _ = m.halloc(64, 1)
        A.append(vp)
        rec('EXP1_ALLOC10', 'HALLOC', vp.addr if vp else 0, ok, ec)
    chk('E1_alloc10_all_unique_valid', A[0].addr == 0x20000000 and A[9].addr == 0x20000900 and m.pool_bitmap == 0x3FF)

    for i in range(8):
        ok, ec, _ = m.hfree(A[i].addr)
        rec('EXP2_FREE_A0_A7', 'HFREE', A[i].addr, ok, ec)
    chk('E2_qcount_reaches_8', m.q_count == 8)
    chk('E2_bitmap_keeps_quarantined_bits_set', m.pool_bitmap == 0x3FF)

    # EXP 3
    m.reset()
    A3 = []
    for _ in range(5):
        ok, ec, vp, _ = m.halloc(64, 1)
        A3.append(vp)
        rec('EXP3_SETUP', 'HALLOC', vp.addr, ok, ec)
    for i in range(3):
        ok, ec, _ = m.hfree(A3[i].addr)
        rec('EXP3_FREE3', 'HFREE', A3[i].addr, ok, ec)
    ok, ec, vp_new, _ = m.halloc(64, 2)
    rec('EXP3_REALLOC', 'HALLOC', vp_new.addr, ok, ec)
    chk('E3_no_premature_reuse_when_not_full', ok and vp_new.addr not in (A3[0].addr, A3[1].addr, A3[2].addr))
    chk('E3_qcount_remains_3_after_alloc', m.q_count == 3)

    # EXP 4 + EXP 5
    m.reset()
    A4 = []
    for _ in range(10):
        ok, ec, vp, _ = m.halloc(64, 1)
        A4.append(vp)
        rec('EXP4_SETUP', 'HALLOC', vp.addr, ok, ec)
    old_a0 = A4[0]
    for i in range(8):
        ok, ec, _ = m.hfree(A4[i].addr)
        rec('EXP4_FILL8', 'HFREE', A4[i].addr, ok, ec)
    ok, ec, _ = m.hfree(A4[8].addr)
    rec('EXP4_EVICT_A8', 'HFREE', A4[8].addr, ok, ec)
    chk('E4_qcount_stays_8_after_A8', m.q_count == 8)
    chk('E4_head_now_A1_after_A8_evicts_A0', m.q[m.q_head] == A4[1].addr)
    chk('E4_A0_evicted_from_quarantine_state', m.hat[0].state == MEM_FREED)
    chk('E4_A1_to_A8_remain_quarantined_bitmap', (m.pool_bitmap & 0x1FE) == 0x1FE)

    ok, ec, new_a0, _ = m.halloc(64, 3)
    rec('EXP5_REUSE', 'HALLOC', new_a0.addr, ok, ec)
    chk('E5_first_reused_is_evicted_A0', ok and new_a0.addr == old_a0.addr)
    chk('E5_generation_incremented_on_reuse', new_a0.gen == old_a0.gen + 1)

    ok_v, ec_v, _ = m.validate_addr_only(new_a0.addr)
    rec('EXP5_VAL_NEW', 'VALIDATE', new_a0.addr, ok_v, ec_v)
    chk('E5_new_reused_obj_validates_ok', ok_v and ec_v == ERR_NONE)

    # Versioned check on stale old_a0 vs new_a0
    ok_old, ec_old, _ = m.validate_versioned(old_a0)
    ok_new, ec_new, _ = m.validate_versioned(new_a0)
    chk('E5_sw_stale_ptr_gen_mismatch', (not ok_old) and ec_old == ERR_GEN_MISMATCH)
    chk('E5_sw_new_ptr_versioned_valid', ok_new and ec_new == ERR_NONE)

    # EXP 6
    m.reset()
    ok, ec, v0, _ = m.halloc(64, 1); rec('EXP6A_NORM', 'HALLOC', v0.addr, ok, ec)
    ok, ec, _ = m.hfree(v0.addr); rec('EXP6A_NORM', 'HFREE', v0.addr, ok, ec)
    chk('E6a_normal_alloc_and_free_pass', ok and ec == ERR_NONE)

    m.reset()
    _, _, v0, _ = m.halloc(64, 1)
    m.hfree(v0.addr)
    ok, ec, _ = m.hfree(v0.addr); rec('EXP6B_DF', 'HFREE_DF', v0.addr, ok, ec)
    chk('E6b_true_double_free_detected', (not ok) and ec == ERR_DOUBLE_FREE)

    m.reset()
    tmp = [m.halloc(64, 1)[2] for _ in range(9)]
    for x in tmp:
        m.hfree(x.addr)
    ok, ec, vr, _ = m.halloc(64, 2); rec('EXP6C_REALLOC', 'HALLOC', vr.addr, ok, ec)
    ok, ec, _ = m.hfree(vr.addr); rec('EXP6C_REFREE', 'HFREE', vr.addr, ok, ec)
    chk('E6c_legal_free_after_evict_realloc_no_FP', ok and ec == ERR_NONE)

    m.reset()
    v0 = m.halloc(64, 1)[2]
    m.hfree(v0.addr)
    ok, ec, vr, _ = m.halloc(64, 2); rec('EXP6C_IMM_ALLOC', 'HALLOC', vr.addr, ok, ec)
    ok, ec, _ = m.hfree(vr.addr); rec('EXP6C_IMM_FREE', 'HFREE', vr.addr, ok, ec)
    chk('E6c_imm_alloc_then_legal_free_no_FP', ok and ec == ERR_NONE)

    m.reset()
    v0 = m.halloc(64, 1)[2]
    m.hfree(v0.addr)
    ok, ec, _ = m.validate_addr_only(v0.addr); rec('EXP6D_UAF_VAL', 'VALIDATE', v0.addr, ok, ec)
    chk('E6d_uaf_validate_detects_quarantined', (not ok) and ec == ERR_USE_AFTER_FREE)

    return rows, checks


def parse_rtl_csv(log_path: str):
    rows = []
    hdr = None
    with open(log_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith('CSV_HEADER,'):
                hdr = line.split(',')[1:]
            elif line.startswith('CSV_OP,'):
                parts = line.split(',')[1:]
                row = dict(zip(hdr, parts))
                rows.append(row)
    return rows


def diff_traces(sw_rows, rtl_rows, fields=('addr', 'q_count', 'q_head', 'q_tail', 'obj_state', 'obj_gen', 'pool_bitmap', 'valid', 'err_code')):
    diffs = []
    n = min(len(sw_rows), len(rtl_rows))
    for i in range(n):
        s, r = sw_rows[i], rtl_rows[i]
        mismatches = {}
        for k in fields:
            sv, rv = str(s[k]).lower(), str(r[k]).lower()
            if sv != rv:
                mismatches[k] = {'sw_model': s[k], 'rtl': r[k]}
        if mismatches:
            diffs.append({
                'seq': s['seq'], 'exp': s['exp'], 'op': s['op'],
                'mismatches': mismatches
            })
    return diffs


def main():
    work = r'D:\project\RISCV-63300\_analysis\table_x_quarantine_repro'
    sw_rows, checks = run_identical_sequence()

    # Save SW model CSV
    csv_path = os.path.join(work, 'data', 'phase2_sw_model_trace.csv')
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(sw_rows[0].keys()))
        w.writeheader()
        w.writerows(sw_rows)

    orig_rtl_rows = parse_rtl_csv(os.path.join(work, 'logs', 'phase1_orig_rtl_suite.log'))
    # Save Original RTL CSV too
    orig_csv = os.path.join(work, 'data', 'phase1_orig_rtl_trace.csv')
    with open(orig_csv, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(orig_rtl_rows[0].keys()))
        w.writeheader()
        w.writerows(orig_rtl_rows)

    diffs = diff_traces(sw_rows, orig_rtl_rows)

    out_lines = []
    out_lines.append('=== PHASE 2: PYTHON REFERENCE MODEL SELF-CHECKS ===')
    passed = sum(1 for _, c in checks if c)
    for name, c in checks:
        out_lines.append(f'  [{"PASS" if c else "FAIL"}] {name}')
    out_lines.append(f'SW_MODEL_SUMMARY: total={len(checks)} pass={passed} fail={len(checks)-passed}')
    out_lines.append(f'\n=== STEP-BY-STEP DIFF: SW REFERENCE MODEL vs ORIGINAL RTL ===')
    out_lines.append(f'Total operations compared: {min(len(sw_rows), len(orig_rtl_rows))}')
    out_lines.append(f'Operations with divergence: {len(diffs)}')
    if diffs:
        d0 = diffs[0]
        out_lines.append(f'FIRST DIVERGENCE at seq={d0["seq"]} ({d0["exp"]} / {d0["op"]}): {json.dumps(d0["mismatches"])}')
    for d in diffs:
        out_lines.append(f'  seq={d["seq"]:02d} [{d["exp"]:15s}] {d["op"]:8s} -> {json.dumps(d["mismatches"])}')

    log_txt = '\n'.join(out_lines) + '\n'
    open(os.path.join(work, 'logs', 'phase2_sw_model_diff.log'), 'w', encoding='utf-8').write(log_txt)
    open(os.path.join(work, 'data', 'phase2_orig_vs_sw_diff.json'), 'w', encoding='utf-8').write(
        json.dumps({'sw_checks': checks, 'diffs': diffs}, ensure_ascii=False, indent=2)
    )
    print(log_txt)


if __name__ == '__main__':
    main()
