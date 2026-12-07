#include "render.h"
struct glyph {
    uint16_t cp, offset;
    int8_t left, top;
    uint8_t width, height, advance;
};
#include "atlas.h"

static const struct glyph *lookup(uint16_t cp) {
    unsigned lo = 0, hi = sizeof glyphs / sizeof glyphs[0];
    while (lo < hi) {
        unsigned mid = lo + (hi - lo) / 2;
        if (glyphs[mid].cp < cp) lo = mid + 1;
        else hi = mid;
    }
    return lo < sizeof glyphs / sizeof glyphs[0] && glyphs[lo].cp == cp ? &glyphs[lo] : 0;
}

static void composite(const struct arabic_surface *s, const struct glyph *g, int x, int y) {
    unsigned pitch = (g->width + 1u) / 2u;
    for (unsigned row = 0; row < g->height; ++row) {
        int yy = y + (int)row;
        if (yy < 0 || yy >= s->height) continue;
        for (unsigned col = 0; col < g->width; ++col) {
            int xx = x + (int)col;
            if (xx < 0 || xx >= s->width) continue;
            unsigned pair = ink[g->offset + row*pitch + col/2];
            uint8_t intensity = (uint8_t)(17 * ((col & 1) ? pair & 15 : pair >> 4));
            uint8_t *dst = s->pixels + (unsigned)yy*s->stride + (unsigned)xx;
            if (*dst < intensity) *dst = intensity;
        }
    }
}

int arabic_render(const uint8_t *input, unsigned bytes, const struct arabic_surface *s) {
    if (!s || !s->pixels || !s->width || !s->height || s->width > 576 || s->height > 288 ||
        s->stride < s->width || s->size < (uint32_t)s->height*s->stride || s->baseline > s->height)
        return -1;
    uint16_t visual[64];
    int count = arabic_layout(input, bytes, visual, 64);
    if (count < 0) return count;
    const struct glyph *resolved[64];
    int advance = 0;
    for (int i = 0; i < count; ++i) {
        resolved[i] = lookup(visual[i]);
        if (!resolved[i]) return -1;
        if (visual[i] < 0x64b || visual[i] > 0x652) advance += resolved[i]->advance;
    }
    if (advance > s->width) return -2;
    int pen = s->width - advance, center = pen, upper = 0, lower = 0;
    for (int i = 0; i < count; ++i) {
        const struct glyph *g = resolved[i];
        if (visual[i] >= 0x64b && visual[i] <= 0x652) {
            int below = visual[i] == 0x64d || visual[i] == 0x650;
            int y = below ? lower : upper - g->height;
            composite(s, g, center - g->width/2, y);
            if (below) lower += g->height; else upper = y;
        } else {
            int x = pen + g->left, y = s->baseline + g->top;
            composite(s, g, x, y);
            center = x + g->width/2;
            upper = y;
            lower = y + g->height;
            pen += g->advance;
        }
    }
    return advance;
}
