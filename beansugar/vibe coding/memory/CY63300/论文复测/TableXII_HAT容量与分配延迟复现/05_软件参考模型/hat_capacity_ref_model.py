#!/usr/bin/env python3
"""Independent Software Reference Model for SEHTAG HAT (N in {64, 128, 256, 512}).
Validates algorithmic state transitions ONLY (never uses Python wall-clock time as hardware cycles).
"""
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

MEM_FREE = 0
MEM_ALLOC = 1
MEM_FREED = 2
MEM_QUARANTINE = 3

ERR_NONE = 0
ERR_HAT_FULL = 2
ERR_POOL_EXHAUSTED = 3
ERR_ADDR_NOT_FOUND = 5
ERR_DOUBLE_FREE = 8
ERR_USE_AFTER_FREE = 9
ERR_INVALID_PTR = 10


@dataclass
class HatEntry:
    addr: int = 0
    size: int = 0
    state: int = MEM_FREE
    tag: int = 0
    gen: int = 0
    magic: int = 0


class HatRefModel:
    def __init__(
        self,
        hat_entries: int = 256,
        pool_blocks: Optional[int] = None,
        pool_block_size: int = 256,
        quarantine_depth: int = 8,
        df_cache_depth: int = 4,
        heap_base: int = 0x20000000,
        search_policy: str = "fixed0",
    ):
        self.hat_entries = hat_entries
        self.pool_blocks = hat_entries if pool_blocks is None else pool_blocks
        self.pool_block_size = pool_block_size
        self.quarantine_depth = quarantine_depth
        self.df_cache_depth = df_cache_depth
        self.heap_base = heap_base
        self.search_policy = search_policy

        self.entries: List[HatEntry] = [HatEntry() for _ in range(hat_entries)]
        self.bitmap: List[int] = [0] * self.pool_blocks
        self.quarantine: deque = deque()
        self.df_cache: List[int] = [0] * df_cache_depth
        self.df_ptr: int = 0
        self.live_count: int = 0
        self.next_search_start: int = 0

    def _find_free_hat_slot(self) -> Tuple[Optional[int], int]:
        start = self.next_search_start if self.search_policy == "next_fit" else 0
        for step in range(self.hat_entries):
            idx = (start + step) % self.hat_entries
            if self.entries[idx].state in (MEM_FREE, MEM_FREED):
                return idx, step + 1
        return None, self.hat_entries

    def _find_free_pool_block(self) -> Optional[int]:
        for b in range(self.pool_blocks):
            if self.bitmap[b] == 0:
                return b
        return None

    def halloc(self, size: int = 64, tag: int = 1) -> Dict:
        slot, search_steps = self._find_free_hat_slot()
        if slot is None:
            return {
                "ok": False, "err": ERR_HAT_FULL, "addr": 0, "slot": None,
                "gen": 0, "search_steps": search_steps, "live_after": self.live_count,
            }
        blk = self._find_free_pool_block()
        if blk is None:
            return {
                "ok": False, "err": ERR_POOL_EXHAUSTED, "addr": 0, "slot": slot,
                "gen": 0, "search_steps": search_steps, "live_after": self.live_count,
            }
        addr = self.heap_base + blk * self.pool_block_size
        self.bitmap[blk] = 1
        e = self.entries[slot]
        e.addr = addr
        e.size = size
        e.state = MEM_ALLOC
        e.tag = tag
        e.gen = (e.gen + 1) & 0xFFFF
        e.magic = 0xA5

        for k in range(self.df_cache_depth):
            if self.df_cache[k] == addr:
                self.df_cache[k] = 0

        self.live_count += 1
        self.next_search_start = (slot + 1) % self.hat_entries
        return {
            "ok": True, "err": ERR_NONE, "addr": addr, "slot": slot,
            "gen": e.gen, "search_steps": search_steps, "live_after": self.live_count,
        }

    def hfree(self, addr: int) -> Dict:
        if addr != 0 and (addr in self.df_cache or addr in self.quarantine):
            return {"ok": False, "err": ERR_DOUBLE_FREE, "live_after": self.live_count}

        found_idx = None
        for idx, e in enumerate(self.entries):
            if e.addr == addr and e.state == MEM_ALLOC:
                found_idx = idx
                break
        if found_idx is None:
            for e in self.entries:
                if e.addr == addr and e.state in (MEM_FREED, MEM_QUARANTINE):
                    return {"ok": False, "err": ERR_DOUBLE_FREE, "live_after": self.live_count}
            return {"ok": False, "err": ERR_ADDR_NOT_FOUND, "live_after": self.live_count}

        e = self.entries[found_idx]
        e.state = MEM_QUARANTINE
        e.magic = 0xDE
        evicted_addr = None
        if len(self.quarantine) < self.quarantine_depth:
            self.quarantine.append(addr)
        else:
            evicted_addr = self.quarantine.popleft()
            for slot_e in self.entries:
                if slot_e.addr == evicted_addr and slot_e.state == MEM_QUARANTINE:
                    slot_e.state = MEM_FREED
            ev_blk = (evicted_addr - self.heap_base) // self.pool_block_size
            self.bitmap[ev_blk] = 0
            self.quarantine.append(addr)

        self.df_cache[self.df_ptr] = addr
        self.df_ptr = (self.df_ptr + 1) % self.df_cache_depth
        self.live_count -= 1
        return {
            "ok": True, "err": ERR_NONE, "slot": found_idx,
            "evicted": evicted_addr, "live_after": self.live_count,
        }

    def validate_ptr(self, addr: int) -> Dict:
        for idx, e in enumerate(self.entries):
            if e.addr <= addr < (e.addr + e.size) and e.size > 0:
                if e.state == MEM_ALLOC and e.magic == 0xA5:
                    return {"ok": True, "err": ERR_NONE, "slot": idx, "gen": e.gen}
                return {"ok": False, "err": ERR_USE_AFTER_FREE, "slot": idx, "gen": e.gen}
        return {"ok": False, "err": ERR_INVALID_PTR, "slot": None, "gen": 0}

    def check_invariants(self) -> List[str]:
        errs = []
        live_entries = [e for e in self.entries if e.state == MEM_ALLOC]
        quar_entries = [e for e in self.entries if e.state == MEM_QUARANTINE]
        if len(live_entries) != self.live_count:
            errs.append(f"live_count mismatch: {self.live_count} vs {len(live_entries)}")
        if len(quar_entries) != len(self.quarantine):
            errs.append(f"quarantine count mismatch: {len(self.quarantine)} vs {len(quar_entries)}")
        # Check non-overlapping live intervals
        intervals = sorted((e.addr, e.addr + e.size) for e in live_entries)
        for a, b in zip(intervals, intervals[1:]):
            if a[1] > b[0]:
                errs.append(f"overlap detected: {hex(a[0])}..{hex(a[1])} vs {hex(b[0])}..{hex(b[1])}")
        # Check duplicate live addresses
        addrs = [e.addr for e in live_entries]
        if len(addrs) != len(set(addrs)):
            errs.append("duplicate live addresses")
        return errs


def self_test():
    for cap in (64, 128, 256, 512):
        m = HatRefModel(hat_entries=cap)
        addrs = []
        for k in range(cap):
            r = m.halloc(size=64, tag=1)
            assert r["ok"], f"cap={cap} alloc {k+1} failed: {r}"
            addrs.append(r["addr"])
        assert m.live_count == cap
        assert len(set(addrs)) == cap
        assert not m.check_invariants()
        # Full table rejection
        r_full = m.halloc(size=64, tag=1)
        assert not r_full["ok"] and r_full["err"] == ERR_HAT_FULL
        # Free 8 objects -> all quarantined -> alloc still fails (ERR_HAT_FULL)
        for k in range(8):
            rf = m.hfree(addrs[k])
            assert rf["ok"]
        assert m.live_count == cap - 8
        r_still_q = m.halloc(size=64, tag=1)
        assert not r_still_q["ok"] and r_still_q["err"] == ERR_HAT_FULL
        # Free 9th -> evicts addrs[0] -> alloc succeeds & reuses addrs[0] with gen=2
        rf9 = m.hfree(addrs[8])
        assert rf9["ok"] and rf9["evicted"] == addrs[0]
        r_rec = m.halloc(size=64, tag=1)
        assert r_rec["ok"] and r_rec["addr"] == addrs[0] and r_rec["gen"] == 2
        assert not m.check_invariants()
    print("HatRefModel self-test PASS across 64/128/256/512.")


if __name__ == "__main__":
    self_test()
