ENTRY(_start)
SECTIONS {
 . = 0;
 .text : { *(.init) *(.text*) }
 .rodata : { *(.rodata*) . = ALIGN(4); }
 _data_lma = .;
 .end 0x3ff0 : { *(.end) }
 ASSERT(_data_lma + SIZEOF(.data) <= 0x3ff0, "ROM overlap")
 .data 0x2000d800 : AT(_data_lma) {
 _data_start = .; *(.data*) *(.sdata*) . = ALIGN(4); _data_end = .;
 }
 .bss (NOLOAD) : {
 _bss_start = .; *(.bss*) *(.sbss*) *(COMMON) . = ALIGN(4); _bss_end = .;
 }
 ASSERT(_bss_end <= 0x2000da00, "insufficient stack reserve")

}