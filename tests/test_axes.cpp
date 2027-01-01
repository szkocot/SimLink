#include "../SimLinkHID/axes.h"
#include <cassert>
int main(){
  assert(scaleAxis(0)==-32767 && scaleAxis(172)==-32767);
  assert(scaleAxis(992)==0 && scaleAxis(1811)==32767 && scaleAxis(2047)==32767);
  for(int n=1;n<2048;n++) assert(scaleAxis(n)>=scaleAxis(n-1));
  uint16_t ch[8]={172,992,1811,992,1792,191,191,1792};
  auto r=makeReport(ch,true,49999);
  assert(r.axes[0]==-32767 && r.axes[1]==0 && r.axes[2]==32767 && !r.axes[3] && r.buttons==9);
  r=makeReport(ch,true,50000);
  assert(!r.axes[0] && !r.axes[1] && r.axes[2]==-32767 && !r.axes[3] && !r.buttons);
  assert(makeReport(ch,false,0).axes[2]==-32767);
  assert(makeReport(nullptr,true,0).buttons==0);
}
