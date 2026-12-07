#ifndef G2_ARABIC_PARAGRAPH_H
#define G2_ARABIC_PARAGRAPH_H
#include "layout.h"
struct line_span { unsigned short begin, end; };
int arabic_plan_lines(const uint8_t *input, unsigned bytes, unsigned width, unsigned limit,
                      struct line_span *lines);
#endif
