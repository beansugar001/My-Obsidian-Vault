# Read-only examination. No halt, resume, reset, peripheral or Flash writes.
proc read_word {address} {
    return [lindex [read_memory $address 32 1] 0]
}
proc stage1_readonly {} {
    init
    set cpu [read_word 0xE000ED00]
    set chip [read_word 0xE0042000]
    echo [format "STM32_ID CPUID=0x%08X DBGMCU_IDCODE=0x%08X" $cpu $chip]
    if {[target current] ne "stm32f1x.cpu" || ($cpu & 0xff0ffff0) != 0x410fc230 ||
        ($chip & 0xfff) != 0x410} {error WRONG_STM32}
    set configs {
        RCC_APB2ENR 0x40021018
        RCC_CFGR 0x40021004
        GPIOA_CRL 0x40010800
        GPIOB_CRH 0x40010C04
        ADC1_CR1 0x40012404
        ADC1_CR2 0x40012408
        ADC1_SMPR2 0x40012410
        ADC1_SQR1 0x4001242C
        ADC1_SQR3 0x40012434
    }
    foreach phase {before after} {
        foreach {name address} $configs {
            set value [read_word $address]
            echo [format "STM32_CONFIG %s %s=0x%08X" $phase $name $value]
            if {$phase eq "before"} {
                set initial($name) $value
            } elseif {$value != $initial($name)} {
                error "CONFIG_CHANGED:$name"
            }
        }
        set a [read_word 0x40010808]
        set b [read_word 0x40010C08]
        echo [format "STM32_PINS %s PA0=%d PB8=%d GPIOA_IDR=0x%08X GPIOB_IDR=0x%08X" $phase [expr {$a & 1}] [expr {($b >> 8) & 1}] $a $b]
    }
    set clocks $initial(RCC_APB2ENR)
    if {($clocks & 8) == 0} {error GPIOB_CLOCK_OFF}
    if {($initial(GPIOB_CRH) & 0xf) != 4} {error PB8_NOT_FLOATING_INPUT}
    if {$initial(ADC1_CR2) != 0} {error ADC1_NOT_IDLE}
    poll
    echo "STM32_POST_ABORT_STATE=[[target current] curstate]"
    echo "STM32_STAGE1_COMPLETE PB8_FLOATING ADC1_IDLE CONFIG_UNCHANGED"
}
if {[catch {stage1_readonly} message]} {echo "STM32_STAGE1_ERROR=$message"}
shutdown
