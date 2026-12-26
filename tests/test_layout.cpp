#include "../SimLinkHID/hid_layout.h"
#include "../SimLinkHID/axes.h"
#include <cassert>
#include <cstdio>
#include <vector>
// Inspect the descriptor the USB host receives, independently of the C++ layout.
int main() {
  unsigned page=0, size=0, count=0, bits=0, id_count=0, inputs=0, collections=0;
  std::vector<unsigned> usages;
  int min=0, max=0; unsigned lo=0,hi=0;
  for (size_t i=0; i<sizeof(kReportDescriptor);) {
    unsigned code=kReportDescriptor[i++], n=code&3, v=0;
    if(n==3) n=4;
    assert(i+n<=sizeof(kReportDescriptor));
    for(unsigned j=0;j<n;++j) v|=static_cast<unsigned>(kReportDescriptor[i++])<<(8*j);
    switch(code & 0xfc) {
      case 0x04: page=v; break;
      case 0x08: usages.push_back(v); break;
      case 0x18: lo=v; break; case 0x28: hi=v; break;
      case 0x14: min=n==2?static_cast<int16_t>(v):static_cast<int>(v); break;
      case 0x24: max=static_cast<int>(v); break;
      case 0x74: size=v; break; case 0x94: count=v; break;
      case 0x84: assert(v==kReportId && ++id_count==1); break;
      case 0xa0:
        assert(v==1 && page==1 && usages.size()==1 && usages[0]==4);
        ++collections; usages.clear(); break;
      case 0x80:
        assert(id_count==1 && collections==1);
        if(inputs==0) assert(v==2 && page==1 && size==16 && count==4 && min==-32767 &&
          max==32767 && usages==std::vector<unsigned>({0x30,0x31,0x32,0x35}));
        else if(inputs==1) assert(v==2 && page==9 && size==1 && count==4 && lo==1 && hi==4 && min==0 && max==1);
        else assert(inputs==2 && (v&1) && size*count==4);
        ++inputs; bits+=size*count; usages.clear(); break;
      case 0x90: case 0xb0: assert(false && "Joystick must not expose output or feature reports"); break;
      case 0xc0: assert(collections==1); --collections; break;
      default: assert(false && "Unexpected descriptor item");
    }
  }
  assert(collections==0 && inputs==3 && bits==sizeof(JoystickReport)*8);
  puts("USB descriptor: input-only joystick, axes/buttons and wire size: OK");
}
