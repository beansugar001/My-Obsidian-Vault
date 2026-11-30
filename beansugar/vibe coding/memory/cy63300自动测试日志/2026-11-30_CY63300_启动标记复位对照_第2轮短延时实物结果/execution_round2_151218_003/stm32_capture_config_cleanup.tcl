# Restore only the exact temporary capture state observed in this run.
proc word {address} {return [lindex [read_memory $address 32 1] 0]}
proc cleanup_capture {} {
    init
    poll
    set cpu [word 0xE000ED00]
    set chip [word 0xE0042000]
    if {[target current] ne "stm32f1x.cpu" || ($cpu & 0xff0ffff0) != 0x410fc230 ||
        ($chip & 0xfff) != 0x410} {error WRONG_STM32}
    if {[[target current] curstate] ne "halted"} {error STM32_NOT_IN_CAPTURE_HALT}
    foreach {address expected} {
        0x40021018 0x0000420D
        0x40021004 0x0038C40A
        0x40010800 0x44444440
        0x40010C04 0x48824444
        0x40012404 0x00000000
        0x40012408 0x00000003
        0x40012410 0x00000007
        0x4001242C 0x00000000
        0x40012434 0x00000000
    } {
        set actual [word $address]
        echo [format "CLEANUP_BEFORE address=0x%08X value=0x%08X" $address $actual]
        if {$actual != $expected} {error CAPTURE_STATE_CHANGED}
    }
    # The original pre-capture ADC registers were all zero.
    foreach address {0x40012408 0x40012404 0x40012410 0x4001242C 0x40012434} {
        mww $address 0
        set actual [word $address]
        echo [format "CLEANUP_ADC address=0x%08X value=0x%08X" $address $actual]
        if {$actual != 0} {error ADC_RESTORE_READBACK_FAILED}
    }
    foreach {address expected} {
        0x40010800 0x44444444
        0x40021018 0x0000400D
        0x40021004 0x0038840A
    } {
        mww $address $expected
        set actual [word $address]
        echo [format "CLEANUP_AFTER address=0x%08X value=0x%08X" $address $actual]
        if {$actual != $expected} {error CLOCK_OR_PIN_RESTORE_FAILED}
    }
    if {[word 0x40010C04] != 0x48824444} {error PB8_CONFIG_CHANGED}
    # The original capture stopped a running STM32, so resume it after cleanup.
    resume
    poll
    echo "CLEANUP_RUN_STATE=[[target current] curstate]"
    if {[[target current] curstate] ne "running"} {error STM32_RESUME_NOT_CONFIRMED}
    echo "STM32_CAPTURE_CONFIG_RECOVERED"
}
if {[catch {cleanup_capture} message]} {echo "STM32_CLEANUP_ERROR=$message"}
shutdown
