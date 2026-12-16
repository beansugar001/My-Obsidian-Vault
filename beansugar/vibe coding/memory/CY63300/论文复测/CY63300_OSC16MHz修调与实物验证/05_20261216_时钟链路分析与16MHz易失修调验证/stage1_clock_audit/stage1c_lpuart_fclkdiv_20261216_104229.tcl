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
    if {![regexp -nocase {0x[0-9a-f]+:\s+([0-9a-f]+)} $out -> v]} {
        error "read invalid addr=[format 0x%08X $addr] out=$out"
    }
    scan $v %x val
    return [expr {$val & 0xffffffff}]
}

proc wr {addr val} {
    mww [format "0x%08X" $addr] [format "0x%08X" $val]
}

proc setcheck {addr val} {
    wr $addr $val
    set got [rd $addr]
    set exp $val
    if {$addr == 0x40003400} { set exp [expr {$val | 2}] }
    if {$got != $exp} {
        error [format "setcheck mismatch addr=0x%08X wrote=0x%08X got=0x%08X exp=0x%08X" $addr $val $got $exp]
    }
}

proc snapshot {tag} {
    echo [format "SNAP_%s prime=0x%08X" $tag [rd 0x4002102C]]
    foreach a {0x40021014 0x40021018 0x4002101C 0x40021020 0x40021024 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
        echo [format "SNAP_%s %08X=%08X" $tag $a [rd $a]]
    }
}

snapshot PRE
foreach a {0x4002101C 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
    if {[rd $a] != 0} { error "not baseline" }
}
if {[rd 0x40021024] != 1} { error "40021024 != 1" }

proc lpuart_probe {tag cp bd maxpolls} {
    # Clean flush: send 1 dummy byte at BAUD=16 (~25 us) so baud counter & shifter are guaranteed idle!
    setcheck 0x40004008 0
    setcheck 0x40004010 16
    setcheck 0x40004008 1
    wr 0x40004000 0x00
    after 10
    setcheck 0x40004008 0
    wr 0x4000400C 0xF
    # Program target BAUD and enable TX + TX_INT
    setcheck 0x40004010 $bd
    setcheck 0x40004008 5
    set t0 [clock microseconds]
    wr 0x40004000 0x55
    set seen 0; set last 0; set first 0; set n 0; set st 1
    while {$n < $maxpolls} {
        set st [rd 0x40004004]
        set t [expr {[clock microseconds] - $t0}]
        incr n
        if {($st & 1) == 0} { set first $t; break }
        set seen 1; set last $t
    }
    set isv [rd 0x4000400C]
    # Flush any residual shift at BAUD=16
    setcheck 0x40004010 16
    after 10
    wr 0x4000400C 0xF
    setcheck 0x40004008 0
    echo [format "LPUART tag=%s cp=%d bd=%d last=%lld first=%lld polls=%d seen=%d st=0x%X is=0x%X" \
        $tag $cp $bd $last $first $n $seen $st $isv]
}

proc spi1_probe {tag cp cr0 div ds maxpolls} {
    setcheck 0x40003400 0
    setcheck 0x40003440 1
    setcheck 0x40003444 [expr {0x10 | ($ds & 0xF)}]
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
    echo [format "SPI1 tag=%s cp=%d cr0=0x%X div=%d ds=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $tag $cp $cr0 $div $ds $last $first $n $seen $st]
}

set spi_saved 0
set rc [catch {
    # Prime SYSCTRL
    wr 0x40021800 0
    # === PART 1: LPUART with PERI_RST soft-reset ===
    wr 0x40021804 0x3
    setcheck 0x40021804 0x3
    wr 0x4002180C 0x200
    setcheck 0x4002180C 0x200
    after 5

    foreach bd {200000 400000 600000 800000 1000000} {
        lpuart_probe LP_CP0 0 $bd 220
    }

    setcheck 0x4002101C 30
    after 15
    foreach bd {400000 800000 1000000} {
        lpuart_probe LP_CP30 30 $bd 150
    }

    setcheck 0x4002101C 0
    after 15
    lpuart_probe LP_CP0_RET 0 600000 150

    # Cleanly disable LPUART
    setcheck 0x40004008 0
    wr 0x40004010 0
    wr 0x40021804 0x0; setcheck 0x40021804 0x0

    # === PART 2: SPI1 with fclk_div = /1 (0x0), /2 (0x4), /4 (0x8) ===
    setcheck 0x4002180C 0x80
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} {
        set spi_orig($a) [rd $a]
    }
    set spi_saved 1
    spi1_probe FDIV_1 0 0 200000 15 60
    setcheck 0x40021800 0x4; after 5
    spi1_probe FDIV_2 0 4 200000 15 100
    setcheck 0x40021800 0x8; after 5
    spi1_probe FDIV_4 0 8 200000 15 180
    setcheck 0x40021800 0x0; after 5
    spi1_probe FDIV_1_RET 0 0 200000 15 60
} msg]

echo "RUN_CODE=$rc MSG=$msg"

wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
wr 0x40021804 0
wr 0x40021808 0
wr 0x40021810 0
after 10
if {$spi_saved} {
    wr 0x4002180C 0x80; after 2
    wr 0x40003400 0
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} { wr $a $spi_orig($a) }
}
wr 0x4002180C 0
snapshot POST
shutdown
