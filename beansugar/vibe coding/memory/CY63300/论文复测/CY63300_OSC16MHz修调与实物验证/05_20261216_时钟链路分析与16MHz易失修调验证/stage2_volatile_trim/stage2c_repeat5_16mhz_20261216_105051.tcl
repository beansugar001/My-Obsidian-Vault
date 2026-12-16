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

proc spi1_meas {tag rep cp reg24 div maxpolls} {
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
    echo [format "SPI1 tag=%s rep=%d cp=%d reg24=0x%X div=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $tag $rep $cp $reg24 $div $last $first $n $seen $st]
}

proc uart0_2byte {tag cp reg24 bd maxpolls} {
    setcheck 0x40003C08 0
    setcheck 0x40003C10 $bd
    wr 0x40003C0C 0xF
    setcheck 0x40003C08 5
    wr 0x40003C00 0xAA
    set p1 0
    while {$p1 < $maxpolls} {
        if {([rd 0x40003C04] & 1) == 0} { break }
        incr p1
    }
    wr 0x40003C0C 0xF
    set t0 [clock microseconds]
    wr 0x40003C00 0x55
    set p2 0; set last2 0; set first2 0; set seen2 0; set st2 1
    while {$p2 < $maxpolls} {
        set st2 [rd 0x40003C04]
        set t [expr {[clock microseconds] - $t0}]
        incr p2
        if {($st2 & 1) == 0} { set first2 $t; break }
        set seen2 1; set last2 $t
    }
    setcheck 0x40003C08 0
    echo [format "UART0 tag=%s cp=%d reg24=0x%X bd=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $tag $cp $reg24 $bd $last2 $first2 $p2 $seen2 $st2]
}

set spi_saved 0
set rc [catch {
    wr 0x40021800 0
    wr 0x4002180C 0x80
    setcheck 0x4002180C 0x80
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} { set spi_orig($a) [rd $a] }
    set spi_saved 1

    # A (Before): Baseline CP=0
    foreach div {400000 1800000} { spi1_meas BASE_PRE 0 0 0x1 $div 180 }

    # B1 (Primary Official Candidate): CP=30 (0x1E), T16=2, FINE=0 -> reg24 = 0x00000005
    # 5 independent repeated 4-point linear regressions (400k, 1.2M, 2.4M, 3.6M)
    setcheck 0x4002101C 30
    setcheck 0x40021024 0x00000005
    after 15
    for {set rep 1} {$rep <= 5} {incr rep} {
        foreach div {400000 1200000 2400000 3600000} {
            spi1_meas CAND_T2 $rep 30 0x5 $div 220
        }
    }

    # B2 (Fine-tuned Candidate): CP=30 (0x1E), T16=3, FINE=28 -> reg24 = (28<<13)|(3<<1)|1 = 0x38007
    # 3 independent repeated 3-point linear regressions (400k, 1.8M, 3.6M)
    setcheck 0x40021024 0x00038007
    after 15
    for {set rep 1} {$rep <= 3} {incr rep} {
        foreach div {400000 1800000 3600000} {
            spi1_meas CAND_T3F28 $rep 30 0x38007 $div 220
        }
    }

    # Independent UART0 cross-check on Primary Candidate (CP=30, T16=2, FINE=0)
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} { wr $a $spi_orig($a) }
    setcheck 0x4002180C 0x100
    setcheck 0x4002101C 30
    setcheck 0x40021024 0x00000005
    after 15
    foreach bd {200000 500000 800000 1000000} {
        uart0_2byte UART0_T2 30 0x5 $bd 120
    }
    wr 0x40003C08 0; wr 0x40003C10 0; wr 0x40003C0C 0xF

    # A (After): Restore CP=0 and confirm SPI1 returns to exact baseline
    setcheck 0x4002101C 0
    setcheck 0x40021024 0x00000001
    setcheck 0x4002180C 0x80
    after 15
    foreach div {400000 1800000} { spi1_meas BASE_POST 0 0 0x1 $div 180 }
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
