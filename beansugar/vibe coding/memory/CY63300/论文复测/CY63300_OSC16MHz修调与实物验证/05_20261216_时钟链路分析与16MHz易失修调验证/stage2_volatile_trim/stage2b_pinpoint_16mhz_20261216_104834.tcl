adapter speed 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
target create riscv.cpu riscv -chain-position riscv.cpu
riscv set_mem_access sysbus
init
halt

proc rd {addr} {
    set out [capture [format "mdw 0x%08X" $addr]]
    if {![regexp -nocase {0x[0-9a-f]+:\s+([0-9a-f]+)} $out -> v]} { error "read invalid $out" }
    scan $v %x val
    return [expr {$val & 0xffffffff}]
}
proc wr {addr val} { mww [format "0x%08X" $addr] [format "0x%08X" $val] }
proc setcheck {addr val} {
    wr $addr $val
    set got [rd $addr]
    set exp $val
    if {$addr == 0x40003400} { set exp [expr {$val | 2}] }
    if {$got != $exp} { error [format "setcheck mismatch %08X wrote=%08X got=%08X exp=%08X" $addr $val $got $exp] }
}
proc snapshot {tag} {
    echo [format "SNAP_%s prime=0x%08X" $tag [rd 0x4002102C]]
    foreach a {0x40021014 0x40021018 0x4002101C 0x40021020 0x40021024 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
        echo [format "SNAP_%s %08X=%08X" $tag $a [rd $a]]
    }
}

snapshot PRE
foreach a {0x4002101C 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
    if {[rd $a] != 0} { error "baseline mismatch" }
}
if {[rd 0x40021024] != 1} { error "40021024 != 1" }

proc spi1_meas {tag cp t16 fine div maxpolls} {
    setcheck 0x40003400 0
    setcheck 0x40003440 1
    setcheck 0x40003444 31
    setcheck 0x40003410 $div
    setcheck 0x40003400 5
    set t0 [clock microseconds]
    wr 0x40003408 0x0000AAAA
    set seen 0; set last 0; set first 0; set n 0; set st 1
    while {$n < $maxpolls} {
        set st [rd 0x40003448]
        set t [expr {[clock microseconds] - $t0}]
        incr n
        if {($st & 1) == 0} { set first $t; break }
        set seen 1; set last $t
    }
    setcheck 0x40003400 0
    echo [format "PIN tag=%s cp=%d t16=%d fine=%d div=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $tag $cp $t16 $fine $div $last $first $n $seen $st]
}

set spi_saved 0
set rc [catch {
    wr 0x40021800 0
    wr 0x4002180C 0x80
    setcheck 0x4002180C 0x80
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} { set spi_orig($a) [rd $a] }
    set spi_saved 1

    # High-res 2-div check around CP=30 (0x1E), t16=0..7 (pure official NVR1 fields, fine=0)
    setcheck 0x4002101C 30
    foreach t16 {0 1 2 3 4 5 6 7} {
        set reg24 [expr {(($t16 & 0x7F) << 1) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas T16_LO 30 $t16 0 400000 50
        spi1_meas T16_HI 30 $t16 0 2400000 180
    }

    # Also check CP=31 (0x1F) with t16=0..4
    setcheck 0x4002101C 31
    foreach t16 {0 1 2 3} {
        set reg24 [expr {(($t16 & 0x7F) << 1) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas CP31_LO 31 $t16 0 400000 50
        spi1_meas CP31_HI 31 $t16 0 2400000 180
    }

    # Also check fine_trim at CP=30, t16=2 and t16=3 (since fine_trim is ALSO in NVR1 word13[18:13]!)
    setcheck 0x4002101C 30
    foreach fine {0 4 8 12 16 24 32} {
        set reg24 [expr {(($fine & 0x3F) << 13) | (3 << 1) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas T3_FINE 30 3 $fine 2400000 180
    }
    foreach fine {0 4 8 12 16} {
        set reg24 [expr {(($fine & 0x3F) << 13) | (2 << 1) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas T2_FINE 30 2 $fine 2400000 180
    }
} msg]

echo "RUN_CODE=$rc MSG=$msg"
wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
after 10
if {$spi_saved} {
    wr 0x4002180C 0x80; after 2
    wr 0x40003400 0
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} { wr $a $spi_orig($a) }
}
wr 0x4002180C 0
snapshot POST
shutdown
