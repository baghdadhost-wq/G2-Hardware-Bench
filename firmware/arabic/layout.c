#include "layout.h"
#include "forms.h"
enum { LIMIT = 64 };
enum direction { RTL, LTR, NUMBER, NEUTRAL };
struct cluster { uint16_t base; uint8_t mark_start, marks, dir; };

static int letter(unsigned c) {
    return c >= 0x621 && c <= 0x64a && (forms[c - 0x621][0] || c == 0x640);
}
static int connects(unsigned c, unsigned form) {
    return letter(c) && (c == 0x640 || forms[c - 0x621][form]);
}
static unsigned lam_alef(unsigned c) {
    switch (c) {
    case 0x622: return 0xfef5;
    case 0x623: return 0xfef7;
    case 0x625: return 0xfef9;
    case 0x627: return 0xfefb;
    default: return 0;
    }
}
static int number(unsigned c) {
    return (c >= '0' && c <= '9') || (c >= 0x660 && c <= 0x669) || (c >= 0x6f0 && c <= 0x6f9);
}
static int direction_of(unsigned c) {
    if (letter(c) || c == 0x61f) return RTL;
    if (number(c)) return NUMBER;
    if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) return LTR;
    if (c == ' ' || c == '.' || c == ',' || c == ':' || c == '!' ||
        c == '-' || c == '/' || c == 0x60c || c == 0x61b ||
        c == 0x66b || c == 0x66c) return NEUTRAL;
    return -1;
}
int arabic_layout(const uint8_t *input, unsigned bytes, uint16_t *visual, unsigned capacity) {
    if (bytes > LIMIT * 2) return -2;
    if (bytes && !input) return -1;
    struct cluster clusters[LIMIT];
    uint16_t marks[LIMIT];
    unsigned count = 0, used_marks = 0, total = 0;
    int previous_strong = RTL;
    for (unsigned i = 0; i < bytes;) {
        unsigned c = input[i++];
        if (c >= 0xc2 && c <= 0xdf && i < bytes && (input[i] & 0xc0) == 0x80)
            c = ((c & 31) << 6) | (input[i++] & 63);
        else if (c >= 128) return -1;
        if (++total > LIMIT) return -2;
        if (c >= 0x64b && c <= 0x652) {
            if (!count || !letter(clusters[count-1].base)) return -1;
            marks[used_marks++] = c;
            ++clusters[count-1].marks;
            continue;
        }
        int dir = direction_of(c);
        if (dir < 0) return -1;
        if (dir == RTL || dir == LTR) previous_strong = dir;
        else if (dir == NUMBER && c <= '9' && previous_strong == LTR) dir = LTR;
        clusters[count++] = (struct cluster){c, used_marks, 0, dir};
    }
    unsigned write = 0;
    int joins_left = 0;
    for (unsigned i = 0; i < count; ++i) {
        struct cluster cell = clusters[i];
        unsigned next = i+1 < count ? clusters[i+1].base : 0;
        int before = joins_left && connects(cell.base, 1);
        int after = connects(cell.base, 2) && connects(next, 1);
        unsigned ligature = cell.base == 0x644 ? lam_alef(next) : 0;
        if (ligature && !cell.marks && !clusters[i+1].marks) {
            cell.base = ligature + before;
            after = 0;
            ++i;
        } else if (letter(cell.base) && cell.base != 0x640) {
            cell.base = forms[cell.base-0x621][before + 2*after];
        }
        clusters[write++] = cell;
        joins_left = after;
    }
    if (write + used_marks > capacity || ((write || used_marks) && !visual)) return -2;
    /* Preserve numeric punctuation inside a number in the same digit set. */
    for (unsigned i = 1; i + 1 < write; ++i) {
        unsigned cp = clusters[i].base;
        unsigned first = clusters[i-1].base, last = clusters[i+1].base;
        if (number(first) && number(last) &&
            ((first <= '9' && last <= '9') || ((first >> 4) == (last >> 4))) &&
            (cp == '.' || cp == ',' || cp == ':' || cp == 0x60c || cp == 0x66b || cp == 0x66c))
            clusters[i].dir = clusters[i-1].dir;
    }
    /* Spaces between Latin words stay inside the LTR span. Numbers are
     * independent spans so Arabic-base numeric fields separated by spaces
     * keep their RTL field order. Other neutrals are outside this subset. */
    for (unsigned i = 0; i < write;) {
        if (clusters[i].dir != NEUTRAL) { ++i; continue; }
        unsigned end = i+1;
        while (end < write && clusters[end].dir == NEUTRAL) ++end;
        int inside = i && end < write && clusters[i-1].dir == LTR && clusters[end].dir == LTR;
        for (; i < end; ++i) clusters[i].dir = inside ? LTR : RTL;
    }
    unsigned out = 0;
    for (unsigned end = write; end;) {
        unsigned start = end-1;
        if (clusters[start].dir != RTL)
            while (start && clusters[start-1].dir != RTL) --start;
        for (unsigned i = start; i < end; ++i) {
            visual[out++] = clusters[i].base;
            for (unsigned j = 0; j < clusters[i].marks; ++j)
                visual[out++] = marks[clusters[i].mark_start+j];
        }
        end = start;
    }
    return (int)out;
}
