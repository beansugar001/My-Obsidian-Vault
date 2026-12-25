ENTRY(_start)
SECTIONS
{
  . = 0;
  .init : { KEEP(*(.init)) }
  .text : { *(.text*) *(.rodata*) }
  .data : { *(.data*) }
  .bss (NOLOAD) : { *(.bss*) *(COMMON) }
}
