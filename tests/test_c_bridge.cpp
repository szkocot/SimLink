#include "simlink_hid.h"
#include "input_internal.h"
#include <cassert>
#include <cstdio>
static int64_t clock_us = 201;
extern "C" int64_t esp_timer_get_time(void) { return clock_us; }
extern "C" void publish_test_frames(void);
extern "C" void publish_partial_frame(uint16_t mask, uint64_t stamp);
int main() {
  publish_test_frames();
  auto r = simlink_snapshot();
  assert(r.axes[0]==-32767 && r.axes[1]==32767 && r.axes[2]==32767 && r.axes[3]==0 && r.buttons==9);
  clock_us=50199; assert(simlink_snapshot().buttons==9);
  clock_us=50200; assert(simlink_snapshot().buttons==0 && simlink_snapshot().axes[2]==-32767);
  simlink_hid_disconnect();
  uint16_t ch[8]={992,992,1811,992,191,191,191,191};
  assert(!simlink_hid_submit(ch,8,clock_us));
  ++clock_us; assert(simlink_hid_submit(ch,8,clock_us));
  assert(simlink_snapshot().axes[2]==32767);
  simlink_hid_disconnect();
  ++clock_us; publish_partial_frame(0x10, clock_us);
  assert(simlink_snapshot().buttons==0 && simlink_snapshot().axes[2]==-32767);
  ++clock_us; publish_partial_frame(0x0F, clock_us);
  assert(simlink_snapshot().buttons==1 && simlink_snapshot().axes[2]==32767);
  // Synthetic replay: thousands of partial updates through the actual C ABI.
  // Check independent button observations and neutral output after lost input.
  for (unsigned i=0; i<10000; ++i) {
    clock_us+=1000;
    publish_partial_frame(0x0F | (1u << (4+i%4)), clock_us);
    auto frame=simlink_snapshot();
    assert(frame.axes[0]==-32767 && frame.axes[1]==32767 && frame.axes[2]==32767 && frame.axes[3]==0);
    assert(frame.buttons == (i<3 ? (1u<<(i+1))-1u : 15u));
  }
  clock_us+=50000;
  assert(simlink_snapshot().axes[2]==-32767 && simlink_snapshot().buttons==0);
  ++clock_us; publish_partial_frame(0x0F, clock_us);
  assert(simlink_snapshot().axes[2]==32767 && simlink_snapshot().buttons==0);
  puts("C producer to native adapter: copy, expiry, partial replay and recovery: OK");
}
