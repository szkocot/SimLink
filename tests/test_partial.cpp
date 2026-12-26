#include "../SimLinkHID/frame_store.h"
#include <cassert>
#include <cstdio>

static void neutral(const JoystickReport& r) {
  assert(r.axes[0]==0 && r.axes[1]==0 && r.axes[2]==-32767 && r.axes[3]==0 && r.buttons==0);
}

int main() {
  FrameStore b{};
  uint16_t ch[8] = {172,1811,1811,992,1792,1792,1792,1792};
  // An auxiliary update alone must not invent usable primary axes.
  assert(b.submitPartial(ch,8,0xF0,10,10));
  neutral(b.read(10));
  // An update for only three axes still cannot activate a report.
  assert(b.submitPartial(ch,8,0x07,11,11));
  neutral(b.read(11));
  assert(b.submitPartial(ch,8,0x08,12,12));
  assert(b.read(12).axes[0]==-32767 && b.read(12).axes[2]==32767 && b.read(12).buttons==15);
  // Invalid and stale frames must not refresh any channel or mutate state.
  ch[5]=2048;
  assert(!b.submitPartial(ch,8,0x20,13,13));
  ch[0]=1811;
  assert(!b.submitPartial(ch,8,0x21,13,13));
  assert(b.read(13).axes[0]==-32767); // atomic rejection of incomplete/bad updates
  ch[0]=172;
  assert(!b.submitPartial(ch,8,0,13,13));
  assert(!b.submitPartial(ch,8,0x100,13,13));
  assert(!b.submitPartial(ch,7,0x20,13,13));
  assert(!b.submitPartial(ch,8,0x20,13,12));
  assert(!b.submitPartial(ch,8,0x20,12,13));
  assert(b.read(13).buttons==15);
  // Unobserved aux slots can contain garbage; updated slots alone are read.
  for (uint64_t t=20000;t<=240000;t+=20000) {
    assert(b.submitPartial(ch,8,0x0F,t,t));
  }
  assert(b.read(250009).buttons==15);
  assert(b.read(250010).buttons==0 && b.read(250010).axes[2]==32767);
  // Just one newly observed switch recovers. No resurrection of other stale slots.
  ch[4]=1792;
  assert(b.submitPartial(ch,8,0x10,250011,250011));
  assert(b.read(250011).buttons==1);
  // Updating only the throttle cannot keep roll, pitch and yaw alive.
  assert(b.submitPartial(ch,8,0x04,280000,280000));
  neutral(b.read(290000));
  // Even without a link-loss callback, a gap in primary input drops old buttons.
  assert(b.submitPartial(ch,8,0x0F,290001,290001));
  assert(b.read(290001).axes[2]==32767 && b.read(290001).buttons==0);
  // A disconnect invalidates every channel; delayed updates cannot heal it.
  b.invalidate(300000);
  assert(!b.submitPartial(ch,8,0x0F,299999,300001));
  assert(b.submitPartial(ch,8,0x0F,300001,300001));
  assert(b.read(300001).axes[2]==32767 && b.read(300001).buttons==0);
  neutral(b.read(300000));
  // A report has already been neutral because no update arrived in time.
  // Even if a queued primary update was accepted before that gap, it must
  // not resurrect a previously pressed button once it reaches USB.
  FrameStore delayed{};
  ch[5]=191;
  assert(delayed.submit(ch,8,100,100));
  assert(delayed.read(101).buttons==13);
  neutral(delayed.read(50100));
  assert(delayed.submitPartial(ch,8,0x0F,49999,50101));
  assert(delayed.read(50101).axes[2]==32767 && delayed.read(50101).buttons==0);
  // Refresh one button later than another while axes continue. The older
  // button must expire independently, not all buttons at once.
  FrameStore staggered{};
  ch[5]=191; ch[6]=191; ch[7]=191;
  assert(staggered.submit(ch,8,1000,1000));
  ch[5]=1792;
  assert(staggered.submitPartial(ch,8,0x2F,21000,21000));
  for(uint64_t t=41000;t<=241000;t+=20000) assert(staggered.submitPartial(ch,8,0x0F,t,t));
  assert(staggered.read(250999).buttons==3);
  assert(staggered.read(251000).buttons==2);
  puts("Partial input: unknown/stale axes, independent switch expiry, validation, reconnect: OK");
}
