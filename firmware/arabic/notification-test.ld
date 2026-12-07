/* Maps the standalone diagnostic component in the replay harness only. */
ENTRY(notification_label_update)
_start = notification_label_update;
lv_label_set_text = 0x4b16eb;
SECTIONS {
    . = 0x00810000;
    .text : { KEEP(*(.text.notification_label_update)) *(.text*) *(.rodata*) }
    /DISCARD/ : { *(.ARM.exidx*) *(.comment*) }
}
