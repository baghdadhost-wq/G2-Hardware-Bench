# Width-aware notification labels

The optional notification_label_update_width entry accepts a measured content width in pixels and a NUL-terminated title or body inside a bounded stock field. It breaks Arabic at spaces and explicit LF, shapes each resulting line and calls the copying setter once. ASCII follows the original setter path. It uses the advance metrics of the project's 17px atlas, a maximum of 64 shaped symbols per line, and at most 64 lines. A word that cannot fit, malformed input or unsupported characters leave the previous label intact. Source integration must supply the content width and matching font metrics.

The same line planner now drives the paragraph pixel renderer. Host and Thumb tests covered ten cases including a 511-byte message, mixed Arabic/Latin, consecutive and trailing newlines and failure after a valid line. All return values and complete destination buffers matched. Pixel renderer regression testing compared 13 existing input strings, four widths and four heights against the previous implementation: all 208 results and buffers matched.

## Reproduce

From firmware/arabic generate atlas.h as in RUNTIME.md and set OUT to its directory.

```sh
cc -O2 -Wall -Wextra -Werror -shared -fPIC -I"$OUT" layout.c render.c notification_paragraph.c paragraph-test-setter.c -o "$OUT/w.so"
zig cc -g -target thumb-freestanding-eabi -mcpu=cortex_m3 -Os -ffunction-sections -ffreestanding -fno-stack-protector -nostdlib -I"$OUT" -T "$PWD/paragraph-test.ld" notification_paragraph.c render.c layout.c paragraph-test-setter.c -o "$OUT/w.elf"
zig objcopy -O binary "$OUT/w.elf" "$OUT/w.bin"
python test_notification_paragraph.py "$OUT/w.so" "$OUT/w.bin"
```

The fixture captures the string passed to the setter. It does not load this entry from a retail reset or exercise panel rendering. The official Everything EvenHub README scopes the simulator to plugin preview. Blackwall demonstrates a runtime LE connection and separate ATT transactions; the pinned dashboard scenario does not provide a phone notification transaction. The remaining end-to-end test requires a firmware integration point for the text component and font, then a normal notification delivery scenario that exercises the active view and captures the panel. Hardware installation is deferred.
