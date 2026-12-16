adapter_khz 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
init

proc dmi_op {addr data op} {
    # 40-bit DMI: [39:34]=addr (6b), [33:2]=data (32b), [1:0]=op (0=nop,1=read,2=write)
    set val [expr {(wide($addr) << 34) | ((wide($data) & 0xffffffff) << 2) | ($op & 3)}]
    set hex [format "0x%010llX" $val]
    irscan riscv.cpu 0x11
    set resp [drscan riscv.cpu 40 $hex]
    runtest 12
    return $resp
}

proc dmi_write {addr data} {
    dmi_op $addr $data 2
}

proc dmi_read {addr} {
    dmi_op $addr 0 1
    set resp [dmi_op 0 0 0]
    set v [expr {(wide("0x$resp") >> 2) & 0xffffffff}]
    return $v
}

# 1. Halt hart ONCE without ever clearing dmactive or sending resumereq!
dmi_write 0x10 0x80000001
set dmst [dmi_read 0x11]
echo [format "RAW_DMSTATUS=0x%08X" $dmst]
if {($dmst & 0x00000300) != 0x00000300} { error [format "NOT_HALTED:0x%08X" $dmst] }

# 2. Configure SBA: sbreadonaddr(20)=1, sbaccess(19:17)=2 (32-bit), sbautoincrement(16)=1, sbreadondata(15)=0 (read cleanly via sbaddress0)
# First read without sbreadondata auto-read: write SBCS = 0x00140000 (sbreadonaddr=1, sbaccess=2)
dmi_write 0x38 0x00140000
for {set i 0} {$i < 4} {incr i} {
    set a [expr {0x2000F000 + $i * 4}]
    dmi_write 0x39 $a
    set w [dmi_read 0x3C]
    echo [format "SBA_SRAM 0x%08X = 0x%08X" $a $w]
}
dmi_write 0x39 0x00000000
set f0 [dmi_read 0x3C]
echo [format "SBA_FLASH 0x00000000 = 0x%08X" $f0]

# 3. Also read x1 (ra) via abstract command without resuming:
# COMMAND=0x17: 0x00221001 (aarsize=2, transfer=1, write=0, regno=0x1001=x1)
dmi_write 0x17 0x00221001
set ra [dmi_read 0x04]
echo [format "RAW_RA=0x%08X" $ra]

echo "RAW_NO_RESUME_DONE"
shutdown
