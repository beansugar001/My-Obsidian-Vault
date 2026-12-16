OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
    . = 0x0;
    .text : {
        *(.text)
        . = 0x3F0;
        KEEP(*(.park))
    }
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
