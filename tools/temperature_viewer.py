#!/usr/bin/env python3
"""Read-only local viewer for the temperature-only USB diagnostic."""
import argparse
import json
import math
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PATTERN = re.compile(rb'TEMP_C (-?\d+(?:\.\d+)?) ELAPSED_S (\d+(?:\.\d+)?)'
                     rb'(?: TEMP_STATE (OK|WARN|CUT) TEMP_MAX_C (-?\d+) LQ (\d+) RSSI (-?\d+) RATE (-?\d+) CUT ([01]))?')
ERROR_PATTERN=re.compile(rb'TEMP_ERROR (install|enable|invalid) (-?\d+)')
PROBE_PATTERN=re.compile(rb'RF_PROBE_RESULT CAPTURE (-?\d+) SESSION (-?\d+)')


def parse_reading(line):
    m=PATTERN.fullmatch(line.strip())
    if not m:
        return None
    c, elapsed=map(float, m.groups()[:2])
    if not math.isfinite(c) or not math.isfinite(elapsed) or not -40 <= c <= 125:
        return None
    return c,elapsed


def parse_status(line):
    """(state, max_c, lq, rssi, rate, cut) from the SimLink receiver status line, or None."""
    m=PATTERN.fullmatch(line.strip())
    if not m or m.group(3) is None:
        return None
    return m.group(3).decode(), int(m.group(4)), int(m.group(5)), int(m.group(6)), int(m.group(7)), m.group(8)==b'1'


def parse_error(line):
    m=ERROR_PATTERN.fullmatch(line.strip())
    return f'Sensor error: {m.group(1).decode()} ({m.group(2).decode()})' if m else None


PAGE='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SimLink · Temperature</title><style>
body{font-family:system-ui,sans-serif;background:#101827;color:#e5edf9;display:grid;place-items:center;min-height:90vh;margin:16px}main{max-width:620px;width:100%;padding:24px;box-sizing:border-box;border:1px solid #354354;border-radius:20px;background:#1a2535}h1{font-size:1.25rem;font-weight:650}#value{font-size:clamp(3rem,12vw,6rem);font-variant-numeric:tabular-nums;font-weight:750;color:#66dfba}#status{color:#bfcedd}small{display:block;color:#9eb0c8;line-height:1.6}#stats{margin-top:16px;font-variant-numeric:tabular-nums}canvas{width:100%;height:100px;border-radius:8px;background:#111b29;margin-top:12px}</style><main><h1>SimLink / XIAO ESP32-S3</h1><div id="value">—</div><div id="status">Waiting for USB data…</div><div id="stats">Minimum — · maximum —</div><small id="probe"></small><small id="result"></small><canvas id="plot" width="540" height="100"></canvas><small>Internal die sensor, not surface temperature. <span id="mode">Temperature diagnostic.</span> Local data only.</small></main><script>
const canvas=document.getElementById('plot'), ctx=canvas.getContext('2d');
async function update(){try{const r=await fetch('/reading',{cache:'no-store'});const d=await r.json();document.getElementById('value').textContent=d.c===null?'—':d.c.toFixed(1)+' °C';document.getElementById('status').textContent=(d.state?d.state+' · ':'')+(d.status||'');document.getElementById('mode').textContent=(d.mode||'')+(d.lq!==null&&d.lq!==undefined?' · LQ '+d.lq+'% · RSSI '+d.rssi+' dBm':'')+(d.cut?' · CUT: reset the board':'');document.getElementById('probe').textContent=d.probe||'';document.getElementById('result').textContent=d.result||'';document.getElementById('stats').textContent=d.c===null?'Minimum — · maximum —':'Minimum '+d.min.toFixed(1)+' °C · maximum '+d.max.toFixed(1)+' °C';ctx.clearRect(0,0,540,100);if(d.history.length>1){let lo=Math.min(...d.history)-1,hi=Math.max(...d.history)+1;ctx.beginPath(); d.history.forEach((v,i)=>{let x=540*i/(d.history.length-1),y=100-100*(v-lo)/(hi-lo);i?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.lineWidth=2;ctx.strokeStyle='#66dfba';ctx.stroke();}}catch(e){document.getElementById('status').textContent='Connection to the local viewer was lost.';}}
update();setInterval(update,500);</script></html>'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--serial',required=True,help='Exact connected diagnostic serial port')
    p.add_argument('--listen-port',type=int,default=0,help='Optional fixed loopback port (0 selects one automatically)')
    args=p.parse_args()
    import serial
    lock=threading.Lock()
    state={'c':None,'min':None,'max':None,'history':[],'last':None,'error':None,'mode':'ELRS receiver','probe':None,'result':None,
           'state':None,'lq':None,'rssi':None,'rate':None,'cut':False}
    last_elapsed=None
    anchor=None
    port=serial.Serial(baudrate=115200,timeout=1,dsrdtr=False,rtscts=False)
    port.port=args.serial
    port.dtr=False
    port.rts=False
    port.open()
    def reader():
        nonlocal last_elapsed,anchor
        try:
            while port.is_open:
                line=port.read_until(b'\n',128)
                if line.strip() in (b'SIMLINK_TEMP_PROBE v1 RF_OFF',b'SIMLINK_RF_PROBE v1 IDLE'):
                    last_elapsed=None; anchor=None
                    mode='Supervised one-shot RF diagnostic' if b'RF_PROBE' in line else 'No-RF temperature diagnostic'
                    with lock: state.update(c=None,min=None,max=None,history=[],last=None,error=None,mode=mode,probe=None,result=None)
                    continue
                if line.strip().startswith(b'RF_PROBE_STATUS '):
                    status=line.strip().split(maxsplit=1)[1]
                    labels={b'WAIT_RELEASE_AND_PRESS':'Hold BOOT for one second only when supervised',b'STARTING':'One-shot receiver starting',b'FINISHED_DISCONNECT_USB_AND_VERIFY':'Finished; disconnect USB and verify',b'WATCHDOG_ERROR':'Watchdog unavailable; no RF started',b'BUTTON_ERROR':'Button unavailable; no RF started',b'POST_TEMP_INHIBIT_DISCONNECT':'Temperature inhibited: disconnect USB',b'SHUTDOWN_UNQUALIFIED_DISCONNECT':'Shutdown not qualified: disconnect USB'}
                    with lock:
                        state['mode']='Supervised one-shot RF diagnostic'
                        state['probe']=labels.get(status,'Unknown diagnostic status')
                    continue
                result=PROBE_PATTERN.fullmatch(line.strip())
                if result:
                    c_code,s_code=map(int,result.groups())
                    with lock:
                        state['result']=f'Snapshot: { {1: "completed",0: "timeout",-1: "failed",-2: "not run"}.get(c_code,"unknown") } · Session: { {1: "SDK cleanup reported success",0: "inhibited",-1: "prepare failed",-2: "capture failed",-3: "shutdown unqualified"}.get(s_code,"unknown") }'
                    continue
                fault=parse_error(line)
                if fault:
                    with lock: state['error']=fault
                    continue
                sample=parse_reading(line)
                if sample is None:
                    continue
                c,elapsed=sample
                status=parse_status(line)
                if status is not None:
                    st,mx,lq,rssi,rate,cut=status
                    with lock:
                        state['state']=st; state['max']=mx; state['lq']=lq; state['rssi']=rssi; state['rate']=rate; state['cut']=cut
                now=time.monotonic()
                if last_elapsed is not None and elapsed<=last_elapsed: continue
                if anchor is None or now-anchor[0]<elapsed-anchor[1]: anchor=(now,elapsed)
                if now-anchor[0]-(elapsed-anchor[1])>3: continue
                last_elapsed=elapsed
                with lock:
                    if state['error']: continue
                    state['c']=c
                    state['min']=c if state['min'] is None else min(state['min'],c)
                    state['max']=c if state['max'] is None else max(state['max'],c)
                    state['last']=now
                    state['history']=(state['history']+[c])[-60:]
                print(f'TEMP_C {c:.2f}',flush=True)
        except (serial.SerialException,OSError):
            with lock: state['error']='USB disconnected'
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            if self.headers.get('Host')!=f'127.0.0.1:{server.server_port}': self.send_error(403);return
            if self.path=='/': body=PAGE.encode(); content='text/html; charset=utf-8'
            elif self.path=='/reading':
                with lock:
                    data={k:v for k,v in state.items() if k not in ('last','error')}
                    data['status']=state['error'] or ('Waiting for readings' if state['last'] is None else ('No recent data' if time.monotonic()-state['last']>3 else 'Live reading'))
                    if data['status']!='Live reading': data['c']=None
                body=json.dumps(data).encode(); content='application/json'
            else: self.send_error(404);return
            self.send_response(200)
            self.send_header('Content-Type',content)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer(('127.0.0.1',args.listen_port),Handler)
    print(f'http://127.0.0.1:{server.server_port}/',flush=True)
    threading.Thread(target=reader,daemon=True).start()
    try: server.serve_forever()
    finally: port.close(); server.server_close()


if __name__=='__main__':
    main()
