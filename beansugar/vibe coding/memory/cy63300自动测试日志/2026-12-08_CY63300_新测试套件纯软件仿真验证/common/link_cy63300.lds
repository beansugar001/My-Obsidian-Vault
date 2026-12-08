/* CY63300 64 KB Flash + 64 KB SRAM Linker Script
 * Flash: 0x00000000 - 0x0000FFFF (64 KB)
 * SRAM : 0x20000000 - 0x2000FFFF (64 KB)
 *   - 0x20000000..0x2000003F: Fixed 64-byte result mailbox (32-bit words only)
 *   - 0x20000040..0x2000FEEF: .data, .bss, stack growth downward
 *   - _sp = 0x2000FFF0 (16-byte aligned top of stack)
 */
OUTPUT_ARCH("riscv")
ENTRY(_start)

MEMORY
{
    FLASH (rx)  : ORIGIN = 0x00000000, LENGTH = 64K
    RAM   (rwx) : ORIGIN = 0x20000040, LENGTH = 64K - 0x40
}

PROVIDE(_sp = 0x2000FFF0);
PROVIDE(_mailbox_base = 0x20000000);

SECTIONS
{
    .text : ALIGN(4)
    {
        KEEP(*(.text.init))
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(4);
        _etext = .;
    } > FLASH

    _sidata = LOADADDR(.data);

    .data : ALIGN(4)
    {
        _sdata = .;
        *(.data .data.*)
        *(.sdata .sdata.*)
        . = ALIGN(4);
        _edata = .;
    } > RAM AT > FLASH

    .bss (NOLOAD) : ALIGN(4)
    {
        _sbss = .;
        *(.bss .bss.*)
        *(.sbss .sbss.*)
        *(COMMON)
        . = ALIGN(4);
        _ebss = .;
    } > RAM

    /DISCARD/ :
    {
        *(.comment)
        *(.eh_frame*)
        *(.riscv.attributes)
    }
}
