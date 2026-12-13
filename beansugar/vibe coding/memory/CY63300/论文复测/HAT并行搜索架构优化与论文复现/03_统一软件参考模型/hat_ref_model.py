#!/usr/bin/env python3
"""Unified Software Reference Model for HAT Parallel Search Architectures (V0-V8).
Supports BOTH:
  - policy='lowest_index' (exact match to V1 serial, V2 grouped, V3 full-parallel, V4 hier-bitmap, V6/V7/V8)
  - policy='freelist_fifo' (exact match to V5 hardware FIFO free-list)
Zero RTL defect copying: implements pure architectural semantics + exact state invariants!
"""
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

MEM_FREE = 0
MEM_ALLOC = 1
MEM_FREED = 2
MEM_QUARANTINE = 3

ERR_NONE = 0
ERR_INVALID_OP = 1
ERR_HAT_FULL = 2
ERR_POOL_EXHAUSTED = 3
ERR_CHECKSUM = 4
ERR_ADDR_NOT_FOUND = 5
ERR_STACK_OVERFLOW = 6
ERR_DOUBLE_FREE = 8
ERR_USE_AFTER_FREE = 9
ERR_INVALID_PTR = 10
ERR_MAGIC_MISMATCH = 11
ERR_GEN_MISMATCH = 12


@dataclass
class HatSlot:
    base: int = 0
    size: int = 0
    state: int = MEM_FREE
    tag: int = 0
    gen: int = 0
    free_cnt: int = 0
    magic: int = 0


class UnifiedHatRefModel:
    def __init__(self, hat_entries: int = 256, block_size: int = 256,
                 heap_base: int = 0x20000000, quarantine_depth: int = 8,
                 df_cache_depth: int = 4, policy: str = "lowest_index"):
        self.N = hat_entries
        self.block_size = block_size
        self.heap_base = heap_base
        self.q_depth = quarantine_depth
        self.df_depth = df_cache_depth
        self.policy = policy
        self.reset()

    def reset(self):
        self.slots: List[HatSlot] = [HatSlot() for _ in range(self.N)]
        self.pool_bitmap: List[int] = [0] * self.N
        self.quarantine: deque = deque()  # entries: (addr, slot_idx)
        self.last_freed: List[int] = [0] * self.df_depth
        self.last_freed_ptr: int = 0
        self.live_count: int = 0
        self.global_alloc_counter: int = 0
        # For V5 Free-List policy: FIFO queue initialized with 0..N-1
        self.freelist: deque = deque(range(self.N))

    def avail_bitmap(self) -> List[int]:
        return [1 if s.state in (MEM_FREE, MEM_FREED) else 0 for s in self.slots]

    def check_double_free(self, addr: int) -> bool:
        if addr == 0:
            return False
        if addr in self.last_freed:
            return True
        for q_addr, _ in self.quarantine:
            if q_addr == addr:
                return True
        return False

    def halloc(self, size: int, tag: int = 1) -> Tuple[bool, int, int, int, int]:
        """Returns (ok, alloc_addr, err_code, slot_idx, new_gen)."""
        if self.policy == "freelist_fifo":
            if not self.freelist:
                return False, 0, ERR_HAT_FULL, -1, 0
            slot_idx = self.freelist.popleft()
            assert self.slots[slot_idx].state in (MEM_FREE, MEM_FREED)
        else:
            slot_idx = -1
            for i, s in enumerate(self.slots):
                if s.state in (MEM_FREE, MEM_FREED):
                    slot_idx = i
                    break
            if slot_idx < 0:
                return False, 0, ERR_HAT_FULL, -1, 0

        # Pool block: lowest-free block (or 1-to-1 slot_idx when policy=='freelist_fifo')
        if self.policy == "freelist_fifo":
            blk = slot_idx
            if self.pool_bitmap[blk] != 0:
                return False, 0, ERR_POOL_EXHAUSTED, -1, 0
        else:
            blk = -1
            for i, b in enumerate(self.pool_bitmap):
                if b == 0:
                    blk = i
                    break
            if blk < 0:
                return False, 0, ERR_POOL_EXHAUSTED, -1, 0

        addr = self.heap_base + blk * self.block_size
        self.pool_bitmap[blk] = 1
        self.global_alloc_counter = (self.global_alloc_counter + 1) & 0xFFFF
        sl = self.slots[slot_idx]
        sl.base = addr
        sl.size = size & 0xFFFF
        sl.state = MEM_ALLOC
        sl.tag = tag & 0xF
        sl.gen = (sl.gen + 1) & 0xFFFF
        sl.free_cnt = 0
        sl.magic = 0xA5
        # REV3: clear stale recent-free entries matching newly allocated addr
        for k in range(self.df_depth):
            if self.last_freed[k] == addr:
                self.last_freed[k] = 0
        self.live_count += 1
        return True, addr, ERR_NONE, slot_idx, sl.gen

    def hfree(self, addr: int) -> Tuple[bool, int, int]:
        """Returns (ok, err_code, slot_idx)."""
        if self.check_double_free(addr):
            return False, ERR_DOUBLE_FREE, -1
        hit = -1
        for i, s in enumerate(self.slots):
            if s.base == addr and s.state == MEM_ALLOC:
                hit = i
                break
        if hit < 0:
            # Check if addr exists in freed/quarantine state
            for i, s in enumerate(self.slots):
                if s.base == addr and s.state in (MEM_FREED, MEM_QUARANTINE):
                    return False, ERR_DOUBLE_FREE, i
            return False, ERR_ADDR_NOT_FOUND, -1

        sl = self.slots[hit]
        sl.state = MEM_QUARANTINE
        sl.magic = 0x5A
        sl.free_cnt = (sl.free_cnt + 1) & 0xFFFF

        if len(self.quarantine) < self.q_depth:
            self.quarantine.append((addr, hit))
        else:
            ev_addr, ev_slot = self.quarantine.popleft()
            if self.slots[ev_slot].state == MEM_QUARANTINE and self.slots[ev_slot].base == ev_addr:
                self.slots[ev_slot].state = MEM_FREED
            ev_blk = (ev_addr - self.heap_base) // self.block_size
            if 0 <= ev_blk < self.N:
                self.pool_bitmap[ev_blk] = 0
            if self.policy == "freelist_fifo":
                self.freelist.append(ev_slot)
            self.quarantine.append((addr, hit))

        self.last_freed[self.last_freed_ptr] = addr
        self.last_freed_ptr = (self.last_freed_ptr + 1) % self.df_depth
        self.live_count -= 1
        return True, ERR_NONE, hit

    def validate(self, addr: int) -> Tuple[bool, int, int]:
        """Returns (ok, err_code, slot_idx)."""
        for i, s in enumerate(self.slots):
            if s.size > 0 and s.base <= addr < s.base + s.size:
                if s.state in (MEM_FREED, MEM_QUARANTINE) or s.magic == 0x5A:
                    return False, ERR_USE_AFTER_FREE, i
                if s.state == MEM_ALLOC and s.magic == 0xA5:
                    return True, ERR_NONE, i
        return False, ERR_INVALID_PTR, -1

    def check_invariants(self) -> List[str]:
        errs = []
        alloc_cnt = sum(1 for s in self.slots if s.state == MEM_ALLOC)
        quar_cnt = sum(1 for s in self.slots if s.state == MEM_QUARANTINE)
        if alloc_cnt != self.live_count:
            errs.append(f"live_count mismatch: {alloc_cnt} vs {self.live_count}")
        if quar_cnt != len(self.quarantine):
            errs.append(f"quarantine count mismatch: {quar_cnt} vs {len(self.quarantine)}")
        # No overlapping live addresses
        live_addrs = [s.base for s in self.slots if s.state == MEM_ALLOC]
        if len(live_addrs) != len(set(live_addrs)):
            errs.append("duplicate live address detected!")
        if sum(self.pool_bitmap) != alloc_cnt + quar_cnt:
            errs.append(f"pool_bitmap ones={sum(self.pool_bitmap)} != alloc+quar={alloc_cnt+quar_cnt}")
        return errs
