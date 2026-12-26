#include "../SimLinkHID/frame_store.h"
#include <cassert>
#include <cstdio>
static void idle(const JoystickReport& r) {
  assert(r.axes[0]==0 && r.axes[1]==0 && r.axes[2]==-32767 && r.axes[3]==0 && r.buttons==0);
}
int main() {
  FrameStore b{};
  uint16_t ch[16] = {172,1811,1811,992,1792,191,191,1792};
  idle(b.read(0));
  assert(b.submit(ch,16,10,10));
  ch[0]=992; // the decoder can reuse its own buffer immediately
  auto r=b.read(11);
  assert(r.axes[0]==-32767 && r.axes[1]==32767 && r.axes[2]==32767 && r.buttons==9);
  assert(b.submit(ch,8,12,12));
  assert(!b.submit(ch,8,11,12));
  assert(!b.submit(ch,8,12,12)); // duplicate cannot extend freshness
  assert(!b.submit(ch,8,20,19)); // other clock or future frame
  assert(!b.submit(nullptr,8,13,13));
  assert(!b.submit(ch,7,13,13));
  ch[7]=2048;
  assert(!b.submit(ch,8,13,13)); ch[7]=191;
  assert(b.read(50011).axes[0]==0 && b.read(50011).axes[2]==32767);
  idle(b.read(50012));
  idle(b.read((1ULL<<32)+13)); // a stopped input must not spring back at micros() rollover
  assert(!b.submit(ch,8,20,60000));
  assert(b.submit(ch,8,60001,60001));
  b.invalidate(60002);
  idle(b.read(60002));
  assert(!b.submit(ch,8,60001,60003));
  assert(b.submit(ch,8,60003,60004));
  assert(b.read(60004).axes[2]==32767);
  idle(b.read(60002)); // no valid report from the future
  puts("Frame lifetime, copy, validation, loss and recovery: OK");
}
