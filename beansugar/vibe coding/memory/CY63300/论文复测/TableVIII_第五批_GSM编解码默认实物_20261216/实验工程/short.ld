ENTRY(_start)
SECTIONS {
 . = 0; .text : { *(.init) *(.text*) }
 .rodata : { *(.rodata*) . = ALIGN(4); }
 initdata = .;
 .data 0x20001000 : AT(initdata) { *(.data*) *(.sdata*) . = ALIGN(4); }
 dsz = SIZEOF(.data);
 .bss (NOLOAD) : { *(.bss*) *(.sbss*) *(COMMON) }
 ASSERT(. <= 0x20003000,"RAM")
 .end 53744 : AT(53744) { KEEP(*(.end)) }
}