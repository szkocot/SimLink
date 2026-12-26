// Real Chromium + actual localhost portal entry point. Uses only synthetic data.
// Node.js >= 22 (built-in WebSocket), Python 3 and a Chromium-compatible browser.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {existsSync, mkdtempSync, readFileSync, rmSync, statSync} from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const root=fileURLToPath(new URL('../',import.meta.url));
const tmp=mkdtempSync(path.join(os.tmpdir(),'simlink-browser-'));
const profile=path.join(tmp,'chromium');
const candidates=[process.env.CHROMIUM,'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser','/usr/bin/chromium','/usr/bin/google-chrome'];
const chromium=candidates.find(p=>p&&existsSync(p));
const phrase='Synthetic Chromium binding phrase 39 ';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn, timeout=10000){const deadline=Date.now()+timeout;while(Date.now()<deadline){const result=await fn();if(result)return result;await sleep(50);}throw new Error('Timed out waiting for browser or portal');}
let portal,browser,ws,logs='';
try {
  assert(chromium,'Set CHROMIUM to a Chromium-compatible executable');
  const launch=process.platform==='darwin'?path.join(root,'SimLink Setup.app/Contents/MacOS/launch'):'python3';
  const args=process.platform==='darwin'?['--no-browser']:[path.join(root,'tools/elrs_portal.py'),'--no-browser'];
  portal=spawn(launch,args,{env:{...process.env,HOME:tmp},stdio:['ignore','pipe','pipe']});
  portal.stdout.on('data',d=>logs+=d);portal.stderr.on('data',d=>logs+=d);
  const origin=await until(()=>logs.match(/http:\/\/127\.0\.0\.1:\d+\//)?.[0]);
  assert(!logs.includes(phrase));
  browser=spawn(chromium,['--headless','--disable-gpu','--disable-background-networking','--no-first-run',
    '--disable-extensions','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0',
    '--user-data-dir='+profile,'about:blank'],{stdio:'ignore'});
  const debug=await until(()=>{const f=path.join(profile,'DevToolsActivePort');return existsSync(f)&&readFileSync(f,'utf8').split('\n')[0];});
  const pages=await until(async()=>{try{return await (await fetch(`http://127.0.0.1:${debug}/json/list`)).json();}catch{return null;}});
  ws=new WebSocket(pages.find(p=>p.type==='page').webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true});});
  let id=0;const pending=new Map();
  ws.addEventListener('close',()=>{for(const {reject} of pending.values())reject(new Error('Browser CDP connection closed'));pending.clear();});
  ws.addEventListener('message',e=>{const msg=JSON.parse(e.data);if(pending.has(msg.id)){const {resolve,reject}=pending.get(msg.id);pending.delete(msg.id);msg.error?reject(new Error('CDP request failed')):resolve(msg.result);}});
  const cdp=(method,params={})=>new Promise((resolve,reject)=>{const seq=++id;pending.set(seq,{resolve,reject});ws.send(JSON.stringify({id:seq,method,params}));});
  async function evaluate(expression){const result=await cdp('Runtime.evaluate',{expression,returnByValue:true});assert(!result.exceptionDetails,'Browser script raised an exception');return result.result.value;}
  await cdp('Page.navigate',{url:origin});
  await until(()=>evaluate("document.getElementById('save')?.disabled===false"));
  assert.equal(await evaluate("document.getElementById('phrase').type"),'password');
  assert.equal(await evaluate("document.getElementById('confirm').type"),'password');
  assert(await evaluate("document.getElementById('status').textContent.includes('No valid local')"));
  const config=path.join(tmp,'.config','simlink','elrs-binding.json');
  const send=(a,b)=>evaluate(`document.getElementById('phrase').value=${JSON.stringify(a)};document.getElementById('confirm').value=${JSON.stringify(b)};document.getElementById('save').click();true`);
  await send(phrase,'Not the same synthetic phrase');
  await until(()=>evaluate("document.getElementById('status').textContent.includes('do not match')"));
  assert(!existsSync(config));
  assert(await evaluate("document.getElementById('phrase').value===''&&document.getElementById('confirm').value===''") );
  await send(phrase,phrase);
  await until(()=>evaluate("document.getElementById('status').textContent.includes('saved locally')"));
  assert.equal(JSON.parse(readFileSync(config,'utf8')).elrs_binding_phrase,phrase);
  assert.equal(statSync(config).mode&0o777,0o600);
  assert(await evaluate(`location.href===${JSON.stringify(origin)}&&document.getElementById('setup').hidden&&document.getElementById('phrase').value===''&&document.getElementById('confirm').value===''`));
  assert(await evaluate(`!document.documentElement.outerHTML.includes(${JSON.stringify(phrase)})&&localStorage.length===0&&sessionStorage.length===0&&document.cookie===''`));
  await until(()=>portal.exitCode!==null);
  assert.equal(portal.exitCode,0);assert(!logs.includes(phrase));
  await assert.rejects(fetch(origin));
  await cdp('Browser.close').catch(()=>{});
  console.log('Chromium portal: launch, hidden input, mismatch/reset, save, private file, no browser storage, server shutdown: OK');
} finally {
  ws?.close();
  for(const child of [browser,portal])if(child&&child.exitCode===null){child.kill('SIGTERM');await Promise.race([new Promise(r=>child.once('exit',r)),sleep(1500)]);}
  rmSync(tmp,{recursive:true,force:true});
}
