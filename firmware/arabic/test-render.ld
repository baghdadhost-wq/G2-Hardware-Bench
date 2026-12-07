ENTRY(vectors)
_start = vectors;
SECTIONS {
    . = 0x438000;
    .vectors : { KEEP(*(.vectors)) }
    .text : { KEEP(*(.text*)) *(.rodata*) }
    /DISCARD/ : { *(.ARM.exidx*) *(.comment*) }
}
