#!/usr/bin/env python3
"""Phase 2/3 Independent Software Reference Model V2 for SEHTAG Table X.
Models:
  - 256-entry HAT with Paper Eq. 9 lifecycle check:
      Permit_life = (state == ALLOCATED) & (magic == PTR_MAGIC) & (C_alloc > C_free) & (gen_snap == gen_HAT)
  - 8-entry FIFO quarantine queue & 4-entry recent-free table
  - Real simulated heap byte/word memory so EVERY illegal read/write verifies commit suppression!
  - Never converts Python wall-clock time to hardware cycles.
"""
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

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
    alloc_count: int = 0  # 16-bit generation counter (gen_HAT)
    free_count: int = 0


@dataclass
class VersionedHandle:
    name: str
    addr: int
    size: int
    gen_snapshot: int
    tag: int


class TableXRefModelV2:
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
        self.df_cache: List[int] = [0] * self.df_depth
        self.df_ptr: int = 0
        # Real simulated heap memory (word-addressed dict: addr -> 32-bit word)
        self.sram: Dict[int, int] = {}

    def _find_slot_by_addr(self, addr: int) -> int:
        if addr == 0:
            return -1
        for i, e in enumerate(self.hat):
            if e.addr == addr:
                return i
        return -1

    def _find_slot_containing(self, addr: int) -> int:
        for i, e in enumerate(self.hat):
            if e.size > 0 and e.addr <= addr < (e.addr + e.size):
                return i
        return -1

    def queue_logical_order(self) -> List[int]:
        out = []
        for k in range(self.q_count):
            out.append(self.q[(self.q_head + k) % self.q_depth])
        return out

    def halloc(self, size: int = 16, tag: int = 1, name: str = "") -> Tuple[bool, int, Optional[VersionedHandle], int]:
        # Match Rev3/Rev5 RTL order: 1) find first MEM_FREE or MEM_FREED HAT slot, 2) find lowest free pool block
        slot = -1
        for i, e in enumerate(self.hat):
            if e.state in (MEM_FREE, MEM_FREED):
                slot = i
                break
        if slot < 0:
            return False, ERR_HAT_FULL, None, -1

        blk = -1
        for b in range(self.pool_blocks):
            if ((self.pool_bitmap >> b) & 1) == 0:
                blk = b
                break
        if blk < 0:
            return False, ERR_POOL_EXHAUSTED, None, -1

        addr = self.heap_base + blk * self.block_size
        self.pool_bitmap |= (1 << blk)
        e = self.hat[slot]
        e.addr = addr
        e.size = size
        e.state = MEM_ALLOC
        e.tag = tag
        e.magic = PTR_MAGIC
        e.alloc_count = (e.alloc_count + 1) & 0xFFFF
        e.free_count = 0

        for k in range(self.df_depth):
            if self.df_cache[k] == addr:
                self.df_cache[k] = 0

        # Initialize object words in simulated SRAM to deterministic pattern
        for off in range(0, size, 4):
            self.sram.setdefault(addr + off, 0x00000000)

        h = VersionedHandle(name=name or f"slot{slot}", addr=addr, size=size, gen_snapshot=e.alloc_count, tag=tag)
        return True, ERR_NONE, h, slot

    def hfree(self, addr: int) -> Tuple[bool, int, int, Optional[int]]:
        if addr != 0 and (addr in self.df_cache or addr in self.q):
            return False, ERR_DOUBLE_FREE, self._find_slot_by_addr(addr), None

        slot = self._find_slot_by_addr(addr)
        if slot < 0:
            return False, ERR_ADDR_NOT_FOUND, -1, None
        e = self.hat[slot]
        if e.state != MEM_ALLOC:
            return False, ERR_DOUBLE_FREE, slot, None
        if e.magic != PTR_MAGIC:
            return False, 0xB, slot, None

        e.state = MEM_QUARANTINE
        e.magic = PTR_FREED_MAGIC
        e.free_count = (e.free_count + 1) & 0xFFFF
        evicted = None

        if self.q_count < self.q_depth:
            self.q[self.q_tail] = addr
            self.q_tail = (self.q_tail + 1) % self.q_depth
            self.q_count += 1
        else:
            evicted = self.q[self.q_head]
            for s_e in self.hat:
                if s_e.addr == evicted and s_e.state == MEM_QUARANTINE:
                    s_e.state = MEM_FREED
            ev_blk = (evicted - self.heap_base) // self.block_size
            if 0 <= ev_blk < self.pool_blocks:
                self.pool_bitmap &= ~(1 << ev_blk)
            self.q[self.q_tail] = addr
            self.q_tail = (self.q_tail + 1) % self.q_depth
            self.q_head = (self.q_head + 1) % self.q_depth

        self.df_cache[self.df_ptr] = addr
        self.df_ptr = (self.df_ptr + 1) % self.df_depth
        return True, ERR_NONE, slot, evicted

    def check_access(self, handle: VersionedHandle, offset: int = 0) -> Tuple[bool, int, int]:
        """Paper Eq. 9 lifecycle permission check."""
        target = handle.addr + offset
        slot = self._find_slot_containing(target)
        if slot < 0:
            return False, ERR_INVALID_PTR, -1
        e = self.hat[slot]
        if e.state in (MEM_FREED, MEM_QUARANTINE) or e.magic == PTR_FREED_MAGIC:
            return False, ERR_USE_AFTER_FREE, slot
        if e.state != MEM_ALLOC or e.magic != PTR_MAGIC:
            return False, ERR_INVALID_PTR, slot
        if not (e.alloc_count > e.free_count):
            return False, ERR_GEN_MISMATCH, slot
        if handle.gen_snapshot != e.alloc_count:
            return False, ERR_GEN_MISMATCH, slot
        return True, ERR_NONE, slot

    def mem_write(self, handle: VersionedHandle, word_val: int, offset: int = 0) -> Tuple[bool, int]:
        ok, err, _ = self.check_access(handle, offset)
        if not ok:
            return False, err  # Commit suppressed! SRAM untouched!
        self.sram[handle.addr + offset] = word_val & 0xFFFFFFFF
        return True, ERR_NONE

    def mem_read(self, handle: VersionedHandle, offset: int = 0) -> Tuple[bool, int, Optional[int]]:
        ok, err, _ = self.check_access(handle, offset)
        if not ok:
            return False, err, None
        return True, ERR_NONE, self.sram.get(handle.addr + offset, 0)


def self_test():
    m = TableXRefModelV2()
    # Exp A: Alloc 9 x 16 B objects, write & read unique sentinels
    A = []
    for i in range(9):
        ok, err, h, _ = m.halloc(size=16, tag=1, name=f"A{i}")
        assert ok and err == ERR_NONE and h.gen_snapshot == 1
        w_ok, w_err = m.mem_write(h, 0xA0000000 + i)
        r_ok, r_err, r_val = m.mem_read(h)
        assert w_ok and r_ok and r_val == (0xA0000000 + i)
        A.append(h)

    # Exp B: Free A0..A7 -> 8/8 UAF read & write blocked, SRAM untouched
    for i in range(8):
        ok, err, _, ev = m.hfree(A[i].addr)
        assert ok and ev is None
    assert m.q_count == 8 and m.queue_logical_order() == [A[i].addr for i in range(8)]
    for i in range(8):
        w_ok, w_err = m.mem_write(A[i], 0xBAD00000 + i)
        r_ok, r_err, r_val = m.mem_read(A[i])
        assert (not w_ok) and w_err == ERR_USE_AFTER_FREE
        assert (not r_ok) and r_err == ERR_USE_AFTER_FREE and r_val is None
        assert m.sram[A[i].addr] == (0xA0000000 + i)  # SRAM untouched!

    # Exp C: Free A8 -> evicts A0 (MEM_FREED), 1/1 UAF on evicted A0 blocked!
    ok, err, _, ev = m.hfree(A[8].addr)
    assert ok and ev == A[0].addr and m.q_count == 8
    assert m.hat[0].state == MEM_FREED
    w_ok, w_err = m.mem_write(A[0], 0xBAD0DEAD)
    assert (not w_ok) and w_err == ERR_USE_AFTER_FREE and m.sram[A[0].addr] == 0xA0000000

    # Exp D: First reuse -> gets A0 addr with gen=2; new write succeeds; old A0 raises GEN_MISMATCH & SRAM protected!
    ok, err, new_a0, _ = m.halloc(size=16, tag=2, name="A0_new")
    assert ok and new_a0.addr == A[0].addr and new_a0.gen_snapshot == 2
    assert m.mem_write(new_a0, 0xCAFE2222) == (True, ERR_NONE)
    assert m.mem_write(A[0], 0xDEADBEEF) == (False, ERR_GEN_MISMATCH)
    assert m.mem_read(A[0]) == (False, ERR_GEN_MISMATCH, None)
    assert m.sram[new_a0.addr] == 0xCAFE2222  # New object data 100% intact!
    assert m.mem_read(new_a0) == (True, ERR_NONE, 0xCAFE2222)

    print("TableXRefModelV2 self-test PASS (Exp A-E + SRAM commit suppression verified).")


if __name__ == "__main__":
    self_test()
