# Zero-resumereq Raw-DMI single-halt SBA sampler (v2, single-session full trace).
# Does NOT define a RISC-V target, does NOT run riscv013_examine,
# does NOT write DMCONTROL=0, does NOT send resumereq, does NOT write DPC or reset.
adapter_khz 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
echo "RAW_PHASE INIT_BEGIN"
init
echo "RAW_PHASE INIT_DONE"

proc dmi_op {addr data op trace_ctrl} {
    set val [expr {(wide($addr) << 34) | ((wide($data) & 0xffffffff) << 2) | ($op & 3)}]
    set hex [format "0x%010llX" $val]
    irscan riscv.cpu 0x11
    set resp [drscan riscv.cpu 40 $hex]
    runtest 12
    if {$trace_ctrl} {
        echo [format "RAW_DMI_TRACE addr=0x%02X data=0x%08X op=%d tx=%s rx=0x%s" $addr $data $op $hex $resp]
    }
    return $resp
}
proc dmi_write {addr data {trace_ctrl 1}} { dmi_op $addr $data 2 $trace_ctrl }
proc dmi_read {addr {trace_ctrl 1}} {
    dmi_op $addr 0 1 $trace_ctrl
    set resp [dmi_op 0 0 0 $trace_ctrl]
    return [expr {(wide("0x$resp") >> 2) & 0xffffffff}]
}
proc read_block_sba {tag base_addr nwords} {
    # SBCS=0x38: sbreadonaddr(20)=1, sbaccess(19:17)=2 (32-bit)
    echo [format "RAW_PHASE READ_%s_BEGIN base=0x%08X nwords=%d" $tag $base_addr $nwords]
    dmi_write 0x38 0x00140000 1
    for {set i 0} {$i < $nwords} {incr i} {
        set a [expr {$base_addr + $i * 4}]
        dmi_write 0x39 $a 0
        set w [dmi_read 0x3C 0]
        echo [format "RAW_%s %d 0x%08X" $tag $i $w]
    }
    echo [format "RAW_PHASE READ_%s_DONE" $tag]
}

# 1. Single haltreq=1, dmactive=1 (ZERO DMCONTROL=0, ZERO resumereq!)
echo "RAW_PHASE HALT_BEGIN"
dmi_write 0x10 0x80000001 1
set dmst [dmi_read 0x11 1]
echo [format "RAW_DMSTATUS=0x%08X" $dmst]
if {($dmst & 0x00000300) != 0x00000300} { error [format "NOT_HALTED:0x%08X" $dmst] }
echo "RAW_PHASE HALT_DONE"

# 2. Read x1 (ra) via abstract register read (transfer=1, write=0, regno=0x1001)
echo "RAW_PHASE READ_RA_BEGIN"
dmi_write 0x17 0x00221001 1
set ra_val [dmi_read 0x04 1]
echo [format "RAW_RA=0x%08X" $ra_val]
echo "RAW_PHASE READ_RA_DONE"

# 3. Single-halt-window SBA reads
read_block_sba MBA 0x2000F000 20
read_block_sba MBB 0x2000F000 20
read_block_sba EXA 0x2000F100 32
read_block_sba IMG 0x00000000 13568
read_block_sba ENC 0x20004000 413
read_block_sba DEC 0x20005000 4000
read_block_sba ITERS 0x20009000 1600

# 4. Re-verify still halted at end of window (still ZERO resumereq!)
echo "RAW_PHASE VERIFY_END_BEGIN"
set dmst2 [dmi_read 0x11 1]
echo [format "RAW_DMSTATUS_END=0x%08X" $dmst2]
echo "RAW_SBA_DONE"
echo "RAW_PHASE SHUTDOWN_BEGIN"
shutdown
