#include "../SimLinkHID/demo.h"
#include "../SimLinkHID/frame_store.h"
#include <cassert>
#include <cstdio>
int main() {
  DemoInput demo; FrameStore f; uint16_t ch[8];
  // Start close to 32-bit uptime wrap; a complete sweep must still work.
  uint32_t t0 = 0xffffff80u;
  for (unsigned phase = 0; phase <= 8000; phase += 1000) {
    demo.sample(true, t0 + phase, ch);
    uint64_t now = (uint64_t(t0)+phase)*1000;
    assert(f.submit(ch, 8, now, now));
    auto r=f.read(now);
    unsigned active=(phase/2000)%4;
    assert(r.buttons==(1<<active));
    for (unsigned i=0; i<4; ++i) {
      auto expected=i==active ? (phase%2000==1000?32767:-32767) : (i==2?-32767:0);
      assert(r.axes[i]==expected);
    }
  }
  demo.sample(false, t0+8001, ch);
  auto r=makeReport(ch,true,0);
  assert(!r.axes[0] && !r.axes[1] && r.axes[2]==-32767 && !r.axes[3] && !r.buttons);
  puts("BOOT bench: four axes, four buttons, release and wrap: OK");
}
