ASM_PREAMBLE = r"""
.section .text
.globl _start
.macro HALLOC rd, rs1, rs2
    .insn r 0x0b, 1, 0, \rd, \rs1, \rs2
.endm
.macro HFREE rs1
    .insn r 0x0b, 2, 0, x0, \rs1, x0
.endm
.macro LDMETA rd, rs1
    .insn r 0x0b, 3, 0, \rd, \rs1, x0
.endm

_start:
    /* Wait 270 cycles for 256-entry HAT INIT FSM to reach IDLE */
    li t0, 70
1:  addi t0, t0, -1
    bnez t0, 1b
"""

ASM_EPILOGUE = r"""
    li x31, 5
99: j 99b
"""


def gen_ldmeta_hit(n_ops=100000, warmup=1000, init_in_window=False):
    wu_block = ""
    if warmup > 0:
        wu_block = f"""
    /* Warm-up ({warmup} LDMeta iterations -> guaranteed MetaCache hit) */
    li   t0, {warmup}
11: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 11b
"""
    if init_in_window:
        emp_blk = f"""
    li   x31, 1
    li   t0, {n_ops}
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
"""
        meas_blk = f"""
    li   x31, 3
    li   t0, {n_ops}
20: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
"""
    else:
        emp_blk = f"""
    /* Empty loop (N={n_ops}) */
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
"""
        meas_blk = f"""
    /* Measured N={n_ops} LDMeta hits */
    li   t0, {n_ops}
    li   x31, 3
20: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
"""
    return ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
{wu_block}
{emp_blk}
{meas_blk}
    li   x29, 0
    bne  t2, s0, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, t2
""" + ASM_EPILOGUE


def gen_ldmeta_miss(n_outer=11111, warmup_outer=112, extra_one=False):
    """9-object round-robin exceeding 8-entry LRU MetaCache -> 100% real misses.
    If extra_one=True: places 1 leading `LDMETA t2, s0` right after `li x31, 3`, followed by
    `n_outer` iterations of `(s1, s2, s3, s4, s5, s6, s7, s8, s0)` => exact `1 + 9*n_outer` ops
    (100,000 for n_outer=11111). This preserves the exact 9-object round-robin LRU order
    (zero extra control instructions, zero NOPs) AND keeps the exact same loop-exit pipeline
    boundary (`bnez t0, 20b; li x31, 4`) as the empty loop (`bnez t0, 10b; li x31, 2`)!
    """
    n_ops = n_outer * 9 + (1 if extra_one else 0)
    if extra_one:
        lead_op = "    LDMETA t2, s0\n"
        loop_order = [f"s{i}" for i in [1, 2, 3, 4, 5, 6, 7, 8, 0]]
        chk_reg = "s0"
    else:
        lead_op = ""
        loop_order = [f"s{i}" for i in range(9)]
        chk_reg = "s8"
    meas_body = "\n".join(f"    LDMETA t2, {r}" for r in loop_order)
    return ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    HALLOC s2, a0, a1
    HALLOC s3, a0, a1
    HALLOC s4, a0, a1
    HALLOC s5, a0, a1
    HALLOC s6, a0, a1
    HALLOC s7, a0, a1
    HALLOC s8, a0, a1

    /* Warm-up ({warmup_outer}*9 ops) */
    li   t0, {warmup_outer}
11: LDMETA t2, s0
    LDMETA t2, s1
    LDMETA t2, s2
    LDMETA t2, s3
    LDMETA t2, s4
    LDMETA t2, s5
    LDMETA t2, s6
    LDMETA t2, s7
    LDMETA t2, s8
    addi t0, t0, -1
    bnez t0, 11b

    /* Empty loop (exact same {n_outer} outer loop iterations!) */
    li   t0, {n_outer}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured {n_ops} real LDMeta misses (zero modulo overhead) */
    li   t0, {n_outer}
    li   x31, 3
{lead_op}20:
{meas_body}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    li   x29, 0
    bne  t2, {chk_reg}, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, t2
""" + ASM_EPILOGUE


def gen_checked_ls_hit(is_store=False, is_base=False, n_ops=100000, warmup=1000, init_in_window=False):
    alloc_code = "    li s0, 0x20000000\n" if is_base else "    li a0, 16\n    li a1, 1\n    HALLOC s0, a0, a1\n"
    op_inst = "sw a2, 0(s0)" if is_store else "lw a3, 0(s0)"
    chk_code = "lw a3, 0(s0)\n    li x29, 0\n    bne a3, a2, 28f\n    li x29, 1"
    wu_block = ""
    if warmup > 0:
        wu_block = f"""
    /* Warm-up ({warmup} iterations -> 100% MetaCache hit on SEHTAG) */
    li   t0, {warmup}
11: {op_inst}
    addi t0, t0, -1
    bnez t0, 11b
"""
    if init_in_window:
        emp_blk = f"""
    li   x31, 1
    li   t0, {n_ops}
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
"""
        meas_blk = f"""
    li   x31, 3
    li   t0, {n_ops}
20: {op_inst}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
"""
    else:
        emp_blk = f"""
    /* Empty loop (N={n_ops}) */
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
"""
        meas_blk = f"""
    /* Measured N={n_ops} {'SW' if is_store else 'LW'} hits */
    li   t0, {n_ops}
    li   x31, 3
20: {op_inst}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
"""
    return ASM_PREAMBLE + alloc_code + f"""
    li   a2, 0x13572468
    sw   a2, 0(s0)
{wu_block}
{emp_blk}
{meas_blk}
    {chk_code}
28: li   x28, {n_ops}
    mv   x27, a3
""" + ASM_EPILOGUE


def gen_checked_ls_miss(is_store=False, is_base=False, n_outer=11111, warmup_outer=112, extra_one=False):
    """9-object round-robin exceeding 8-entry LRU MetaCache -> 100% real misses.
    If extra_one=True: places 1 leading op on s0 right after `li x31, 3`, followed by
    `n_outer` iterations of `(s1..s8, s0)` => exact `1 + 9*n_outer` ops (100,000 for n_outer=11111).
    Preserves exact 9-object round-robin LRU miss sequence AND identical loop-exit boundary!
    """
    n_ops = n_outer * 9 + (1 if extra_one else 0)
    if is_base:
        alloc_code = "\n".join(f"    li s{i}, {hex(0x20000000 + i * 64)}" for i in range(9)) + "\n"
    else:
        alloc_code = "    li a0, 16\n    li a1, 1\n" + "\n".join(f"    HALLOC s{i}, a0, a1" for i in range(9)) + "\n"
    init_mem = "\n".join(f"    sw a2, 0(s{i})" for i in range(9))
    wu_ops = "\n".join((f"    sw a2, 0(s{i})" if is_store else f"    lw a3, 0(s{i})") for i in range(9))
    if extra_one:
        lead_op = "    sw a2, 0(s0)\n" if is_store else "    lw a3, 0(s0)\n"
        loop_order = [1, 2, 3, 4, 5, 6, 7, 8, 0]
        chk_reg = "s0"
    else:
        lead_op = ""
        loop_order = list(range(9))
        chk_reg = "s8"
    meas_ops = "\n".join((f"    sw a2, 0(s{i})" if is_store else f"    lw a3, 0(s{i})") for i in loop_order)
    return ASM_PREAMBLE + alloc_code + f"""
    li   a2, 0x24681357
{init_mem}

    /* Warm-up ({warmup_outer}*9 ops) */
    li   t0, {warmup_outer}
11:
{wu_ops}
    addi t0, t0, -1
    bnez t0, 11b

    /* Empty loop ({n_outer} outer iters) */
    li   t0, {n_outer}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured {n_ops} real MetaCache-miss {'SW' if is_store else 'LW'} */
    li   t0, {n_outer}
    li   x31, 3
{lead_op}20:
{meas_ops}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    lw   a3, 0({chk_reg})
    li   x29, 0
    bne  a3, a2, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, a3
""" + ASM_EPILOGUE


