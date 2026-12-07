#include "paragraph.h"
#include "notification_label.h"

/* Build the visual string completely before notifying LVGL. A 511-byte field
 * expands to at most 766 UTF-8 bytes (two-byte Arabic to three-byte forms).
 * Wrapping replaces spaces/newlines and never increases that bound. */
int notification_label_update_width(struct _lv_obj_t *label, const uint8_t *text,
                                    unsigned capacity, unsigned width) {
    if (!label || !text || !width || width > 576 || !capacity || capacity > 512) return -1;
    unsigned bytes = 0;
    int ascii = 1;
    while (bytes < capacity && text[bytes]) {
        if (text[bytes++] >= 128) ascii = 0;
    }
    if (bytes == capacity) return -2;
    if (ascii) {
        lv_label_set_text(label, (const char *)text);
        return 0;
    }
    struct line_span lines[64];
    int count = arabic_plan_lines(text, bytes, width, 64, lines);
    if (count < 0) return count;
    char visual[768];
    unsigned used = 0;
    for (int i = 0; i < count; ++i) {
        uint16_t glyphs[64];
        int length = arabic_layout(text + lines[i].begin, lines[i].end - lines[i].begin, glyphs, 64);
        if (length < 0) return length;
        if (i) visual[used++] = '\n';
        for (int j = 0; j < length; ++j)
            used += arabic_encode_glyph(glyphs[j], visual + used);
    }
    visual[used] = 0;
    lv_label_set_text(label, visual);
    return 0;
}
