# Runtime single-line renderer

The Cortex-M55 in the fixed Blackwall board ran one diagnostic image. After reset the driver supplied successive logical UTF-8 lines through a test buffer, without replacing code, glyph records or the board. The ARM code selected joining forms, ordered the runs, looked up the glyphs, and wrote the 256 by 48 grayscale surface. The contact sheet shows the first five guest buffers in order. The sixth input repeats the first. The seventh verifies unsupported input. The additional paragraph cases check automatic wrapping, explicit breaks, a trailing empty line and fail-before-draw behavior. The test surface is distinct from the G2 panel.

![Rendered guest buffers](evidence/runtime-lines.png)

## Reproduction

Use Renode 1.17.0, Zig 0.13.0, a host C compiler, Pillow, fontTools and the two pinned font files. From the repository root, set OUT to an empty temporary directory and RENODE to the Renode executable. The runner uses the unchanged Blackwall stock24 board, loads only the diagnostic firmware and never connects to a device.

```sh
D=firmware/arabic
mkdir -p "$OUT"
python "$D/generate_atlas.py" /usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf /usr/share/fonts/truetype/noto/NotoSans-Regular.ttf "$OUT/atlas.h"
cc -O2 -std=c11 -Wall -Wextra -Werror -fPIC -shared "$D/layout.c" "$D/render.c" -I"$OUT" -o "$OUT/text.so"
zig cc -g -target thumb-freestanding-eabi -mcpu=cortex_m3 -Os -ffreestanding -fno-stack-protector -nostdlib -T"$D/test-render.ld" "$D/layout.c" "$D/render.c" "$D/render-fixture.c" -I"$OUT" -o "$OUT/fixture.elf"
zig objcopy -O binary "$OUT/fixture.elf" "$OUT/fixture.bin"
python "$D/test_layout.py" "$OUT/text.so"
python "$D/run_render.py" "$OUT" "$RENODE"
python "$D/check_render.py" "$OUT"
```

The target uses the common Thumb instruction subset on the M55. The atlas stores packed 4-bit ink. The output accepts a caller-owned 8-bit buffer with declared size, stride, width and baseline. It composites ink for one bounded Arabic-base line. Mark positioning is approximate. The paragraph API wraps whole words using the shaped pixel advance, respects explicit LF and right-aligns each resulting line. It rejects a word wider than the surface and validates every line before drawing. General paragraph bidi and complete Unicode coverage remain open.

## System integration

Blackwall's controller notification test exercises internal WSF event 38. The stock dashboard test exchanges a virtual touch and UART replies. Neither drives a phone notification containing title and body. The protocol review in Blackwall also labels the application-level schema unverified. A verified notification event and its text-buffer lifetime are still needed before calling the renderer from the retail UI. Run two distinct phone notifications on the same stock-derived image and compare actual panel buffers before claiming this integration. No device update package is produced by this test.
