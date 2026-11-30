# ST-Link only. Sample PA0/ADC1 (target rail) and high-impedance PB8 (boot marker).
proc word {address} {
    return [lindex [read_memory $address 32 1] 0]
}

proc adc_wait {address mask expected} {
    for {set attempt 0} {$attempt < 100} {incr attempt} {
        if {([word $address] & $mask) == $expected} {return}
        sleep 1
    }
    error [format "ADC_TIMEOUT addr=0x%08X mask=0x%08X" $address $mask]
}

proc sample_rail {} {
    global saved_clock saved_prescale saved_pin saved_adc was_running
    init
    set cpu [word 0xE000ED00]
    set chip [word 0xE0042000]
    if {[target current] ne "stm32f1x.cpu" || ($cpu & 0xff0ffff0) != 0x410fc230 ||
        ($chip & 0xfff) != 0x410} {error WRONG_TARGET}
    poll
    set was_running [[target current] curstate]
    if {$was_running ni {running halted}} {error "STM32_INVALID_STATE:$was_running"}
    if {$was_running eq "running"} {halt 2000}
    if {[[target current] curstate] ne "halted"} {error STM32_NOT_HALTED}
    set clock [word 0x40021018]
    set cfgr [word 0x40021004]
    if {($clock & 8) == 0 || ([word 0x40010C04] & 0xf) != 4} {error PB8_NOT_FLOATING_INPUT}
    if {($clock & 0x600) != 0} {error ADC_ALREADY_IN_USE}
    set saved_clock $clock
    set saved_prescale $cfgr
    mww 0x40021004 [expr {($cfgr & ~0xc000) | 0xc000}]
    mww 0x40021018 [expr {$clock | 0x204}]
    set saved_pin [word 0x40010800]
    foreach address {0x40012404 0x40012408 0x40012410 0x4001242C 0x40012434} {
        set saved_adc($address) [word $address]
    }
    if {$saved_adc(0x40012408) != 0} {error ADC_UNEXPECTED_INITIAL_CR2}
    mww 0x40010800 [expr {$saved_pin & ~0xf}]
    mww 0x40012404 0
    mww 0x40012410 [expr {$saved_adc(0x40012410) | 7}]
    mww 0x4001242C 0
    mww 0x40012434 0
    if {([word 0x40010800] & 0xf) != 0} {error PA0_NOT_ANALOG_INPUT}
    mww 0x40012408 1
    sleep 2
    mww 0x40012408 9
    adc_wait 0x40012408 8 0
    mww 0x40012408 5
    adc_wait 0x40012408 4 0
    mww 0x40012408 3
    mww 0x40012408 3
    adc_wait 0x40012400 2 2
    echo "ADC_READY PA0_VDD PB8_MARKER"
    for {set n 1} {$n <= 5200} {incr n} {
        if {[file exists $::env(STM32_RAIL_STOP)]} {break}
        adc_wait 0x40012400 2 2
        set raw [expr {[word 0x4001244C] & 0xfff}]
        set level [expr {([word 0x40010C08] >> 8) & 1}]
        echo [format "BOOT_SAMPLE %04d RAW=%04d PB8=%d" $n $raw $level]
        sleep 35
    }
}

proc restore_adc {} {
    global saved_clock saved_prescale saved_pin saved_adc was_running
    if {[info exists saved_adc(0x40012408)]} {
        mww 0x40012408 0
        foreach address {0x40012404 0x40012410 0x4001242C 0x40012434 0x40012408} {
            mww $address $saved_adc($address)
        }
    }
    if {[info exists saved_pin]} {mww 0x40010800 $saved_pin}
    if {[info exists saved_clock]} {
        mww 0x40021018 $saved_clock
        mww 0x40021004 $saved_prescale
    }
    if {[info exists was_running] && $was_running eq "running"} {resume}
}

set status [catch {sample_rail} problem]
set restored [catch {restore_adc} restore_problem]
if {$status || $restored} {
    echo "ADC_ERROR sample=$status:$problem restore=$restored:$restore_problem"
} else {
    echo "ADC_COMPLETE STM32_CONFIG_RESTORED"
}
shutdown
