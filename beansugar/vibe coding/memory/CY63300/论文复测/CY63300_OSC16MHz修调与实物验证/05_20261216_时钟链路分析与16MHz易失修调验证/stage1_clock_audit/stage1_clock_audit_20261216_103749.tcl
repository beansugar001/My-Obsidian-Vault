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
    if {$addr == 0x40003400} {
        set exp [expr {$val | 2}]
    }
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

# Verify clean baseline before any volatile write
foreach a {0x4002101C 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
    set v [rd $a]
    if {$v != 0} {
        error [format "baseline mismatch %08X=%08X expected 0" $a $v]
    }
}
if {[rd 0x40021024] != 1} {
    error [format "baseline mismatch 40021024=%08X expected 1" [rd 0x40021024]]
}

proc spi1_probe {tag cp cr0 div ds nwords maxpolls} {
    setcheck 0x40003400 0
    setcheck 0x40003440 1
    setcheck 0x40003444 [expr {0x10 | ($ds & 0xF)}]
    setcheck 0x40003410 $div
    setcheck 0x40003400 5
    set t0 [clock microseconds]
    for {set i 0} {$i < $nwords} {incr i} {
        wr 0x40003408 0x0000AAAA
    }
    set seen 0
    set last 0
    set first 0
    set n 0
    set st 1
    while {$n < $maxpolls} {
        set st [rd 0x40003448]
        set t [expr {[clock microseconds] - $t0}]
        incr n
        if {($st & 1) == 0} {
            set first $t
            break
        }
        set seen 1
        set last $t
    }
    set fifo_end [rd 0x4000340C]
    setcheck 0x40003400 0
    echo [format "SPI1 tag=%s cp=%d cr0=0x%X div=%d ds=%d nw=%d last=%lld first=%lld polls=%d seen=%d st=0x%X fifo=0x%X" \
        $tag $cp $cr0 $div $ds $nwords $last $first $n $seen $st $fifo_end]
}

proc uart0_probe {tag cp bd nbytes maxpolls} {
    # Disable TX, clear INT_STAT, set baud, enable TX + TX_INT
    setcheck 0x40003C08 0
    wr 0x40003C0C 0xF
    setcheck 0x40003C10 $bd
    setcheck 0x40003C08 5
    set st0 [rd 0x40003C04]
    set is0 [rd 0x40003C0C]
    set t0 [clock microseconds]
    for {set i 0} {$i < $nbytes} {incr i} {
        wr 0x40003C00 0x55
    }
    set seen 0
    set last 0
    set first 0
    set n 0
    set st 0
    set isv 0
    while {$n < $maxpolls} {
        set st [rd 0x40003C04]
        set t [expr {[clock microseconds] - $t0}]
        incr n
        if {($st & 1) == 0} {
            set first $t
            break
        }
        set seen 1
        set last $t
    }
    set isv [rd 0x40003C0C]
    # Flush by setting tiny baud=16 and waiting briefly so shift reg finishes cleanly
    setcheck 0x40003C10 16
    after 10
    wr 0x40003C0C 0xF
    setcheck 0x40003C08 0
    echo [format "UART0 tag=%s cp=%d bd=%d nb=%d st0=0x%X is0=0x%X last=%lld first=%lld polls=%d seen=%d st=0x%X is=0x%X" \
        $tag $cp $bd $nbytes $st0 $is0 $last $first $n $seen $st $isv]
}

set spi_saved 0
set uart_saved 0

set rc [catch {
    # Prime SYSCTRL AHB write path (learned from spi5.tcl / compare2.cfg)
    wr 0x40021800 0
    wr 0x4002180C 0x80
    setcheck 0x4002180C 0x80

    # Save SPI1 original regs
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} {
        set spi_orig($a) [rd $a]
        echo [format "SPI1_ORIG %08X=%08X" $a $spi_orig($a)]
    }
    echo [format "SPI1_INIT_FIFO=%08X STA=%08X" [rd 0x4000340C] [rd 0x40003448]]
    set spi_saved 1

    # Also read FLS_READ (0x40022004) read-only check by temporarily enabling flsc_hclken? No, test direct read first!
    echo [format "FLS_READ_DIRECT=%08X" [rd 0x40022004]]

    # === TEST 1A: SPI1 multi-div linear fit at cp=0, DS=15 ===
    foreach div {200000 400000 800000 1200000 1800000} {
        spi1_probe T1A_DIV 0 0 $div 15 1 200
    }

    # === TEST 1A2: SPI1 multi-DATA_SIZE at cp=0, div=400000 ===
    foreach ds {3 7 11 15} {
        spi1_probe T1A_DS 0 0 400000 $ds 1 80
    }

    # === TEST 1A3: SPI1 multi-word FIFO burst at cp=0, div=400000, DS=15 ===
    foreach nw {1 2 3} {
        spi1_probe T1A_NW 0 0 400000 15 $nw 160
    }

    # === TEST 1B: SYSCTL_CR0 pclk_div and fclk_div proof (with full readback!) ===
    # Baseline CR0=0
    spi1_probe T1B_CR0_0 0 0 400000 15 1 80
    # pclk_div = /2 (CR0 = 0x1)
    setcheck 0x40021800 0x1
    after 5
    echo [format "T1B_CHECK_CR0_1 cr0=0x%X clken=0x%X spi_ctrl=0x%X" [rd 0x40021800] [rd 0x4002180C] [rd 0x40003400]]
    spi1_probe T1B_PCLK2 0 1 400000 15 1 120
    # fclk_div = /2 (CR0 = 0x4)
    setcheck 0x40021800 0x4
    after 5
    echo [format "T1B_CHECK_CR0_4 cr0=0x%X clken=0x%X spi_ctrl=0x%X" [rd 0x40021800] [rd 0x4002180C] [rd 0x40003400]]
    spi1_probe T1B_FCLK2 0 4 400000 15 1 120
    # Restore CR0 = 0 and verify return to baseline
    setcheck 0x40021800 0x0
    after 5
    spi1_probe T1B_CR0_RESTORE 0 0 400000 15 1 80

    # Restore SPI1 regs before switching to UART0
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} {
        wr $a $spi_orig($a)
    }

    # === TEST 1C: Independent UART0 (0x40003C00) multi-BAUD linear fit ===
    setcheck 0x4002180C 0x100
    after 5
    foreach a {0x40003C04 0x40003C08 0x40003C0C 0x40003C10} {
        set uart_orig($a) [rd $a]
        echo [format "UART0_ORIG %08X=%08X" $a $uart_orig($a)]
    }
    set uart_saved 1

    # Check 1-byte vs 2-byte Tx_buf_full behavior first at bd=400000
    uart0_probe T1C_1B_400K 0 400000 1 120
    uart0_probe T1C_2B_400K 0 400000 2 180

    # Multi-BAUD linear fit at cp=0 (1 byte)
    foreach bd {200000 400000 600000 800000 1000000} {
        uart0_probe T1C_CP0 0 $bd 1 200
    }

    # Switch to cp=30 (0x1E), test UART0 at 400k, 800k, 1000k
    setcheck 0x4002101C 30
    after 15
    foreach bd {400000 800000 1000000} {
        uart0_probe T1C_CP30 30 $bd 1 150
    }

    # Restore cp=0 and verify UART0 returns to baseline (A-B-A)
    setcheck 0x4002101C 0
    after 15
    uart0_probe T1C_CP0_RET 0 600000 1 150
} msg]

echo "RUN_CODE=$rc MSG=$msg"

# Unconditional restore to baseline
wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
after 10

if {$uart_saved} {
    wr 0x4002180C 0x100
    after 2
    wr 0x40003C08 0
    wr 0x40003C0C 0xF
    wr 0x40003C10 $uart_orig(0x40003C10)
    wr 0x40003C08 $uart_orig(0x40003C08)
    echo [format "UART0_RESTORED ctrl=%08X baud=%08X stat=%08X" [rd 0x40003C08] [rd 0x40003C10] [rd 0x40003C04]]
}
if {$spi_saved} {
    wr 0x4002180C 0x80
    after 2
    wr 0x40003400 0
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} {
        wr $a $spi_orig($a)
        echo [format "SPI1_RESTORED %08X=%08X exp=%08X" $a [rd $a] $spi_orig($a)]
    }
}
wr 0x4002180C 0
wr 0x40021804 0
wr 0x40021808 0
wr 0x40021810 0
snapshot POST
shutdown
