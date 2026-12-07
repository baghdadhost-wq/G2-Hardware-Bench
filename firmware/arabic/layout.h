#ifndef G2_ARABIC_LAYOUT_H
#define G2_ARABIC_LAYOUT_H
#include <stdint.h>

/* One logical UTF-8, Arabic-base line to visual left-to-right glyph order.
 * Nonnegative result is the number of UTF-16 code units written. Output is
 * untouched on error: -1 unsupported input, -2 input/output limit. */
int arabic_layout(const uint8_t *input, unsigned bytes, uint16_t *visual, unsigned capacity);
#endif
