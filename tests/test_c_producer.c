#include "simlink_hid.h"
#include <assert.h>
// Compile as C, not C++. IDF's native decoder/producer need not be rewritten.
void publish_test_frames(void) {
    uint16_t ch[16] = {172,1811,1811,992,1792,191,191,1792};
    assert(simlink_hid_submit(ch, 16, 200));
    ch[0] = 1811;
    assert(!simlink_hid_submit(ch, 16, 199));
    assert(!simlink_hid_submit(ch, 7, 201));
}

// A source that updates the primary axes and auxiliary slots independently.
void publish_partial_frame(uint16_t mask, uint64_t accepted) {
    uint16_t ch[8] = {172,1811,1811,992,1792,1792,1792,1792};
    // Deliberately poison unobserved slots to test that only updated values matter.
    for (unsigned i = 0; i < 8; ++i) if (!(mask & (1u << i))) ch[i] = 0xffff;
    assert(simlink_hid_submit_partial(ch, 8, mask, accepted));
}
