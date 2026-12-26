"""Exercise the actual page offline in a private, disposable headless Chromium profile."""
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
candidates = [os.getenv("CHROMIUM"), shutil.which("chromium"), shutil.which("google-chrome"),
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"]
browser = next((p for p in candidates if p and os.access(p, os.X_OK)), None)
if not browser:
    raise SystemExit("Set CHROMIUM to a Chromium-compatible executable.")
setup = """<script>
let pads=[], frame;
window.requestAnimationFrame = cb=>{frame=cb; return 1};
Object.defineProperty(navigator,'getGamepads',{value:()=>pads});
</script>"""
checks = """<script>
try {
 function check(ok, label){if(!ok)throw new Error(label)}
 const field=id=>document.getElementById(id);
 check(field('state').textContent==='No signal','initial state');
 pads=[{id:'SimLink',index:0,connected:true,axes:[-1,0,1,0],buttons:[1,0,0,1].map(value=>({value}))}];
 frame();
 check(field('channel').options.length===8 && field('value').textContent==='-1.000','axes and buttons');
 check(field('coverage').textContent==='Axes 0/4 · Buttons 0/4','not yet exercised');
 pads[0].axes=[1,1,-1,1]; pads[0].buttons=[0,1,1,0].map(value=>({value})); frame();
 pads[0].axes=[-1,-1,1,-1]; pads[0].buttons=[1,0,0,1].map(value=>({value})); frame();
 check(field('coverage').textContent==='Axes 4/4 · Buttons 4/4','input sweep coverage');
 const disconnect=new Event('gamepaddisconnected'); Object.defineProperty(disconnect,'gamepad',{value:pads[0]});
 window.dispatchEvent(disconnect); frame();
 check(field('coverage').textContent==='Axes 0/4 · Buttons 0/4','same device reconnected between draws');
 pads[0].axes=[1,1,-1,1]; pads[0].buttons=[0,1,1,0].map(value=>({value})); frame();
 pads[0].axes=[-1,-1,1,-1]; pads[0].buttons=[1,0,0,1].map(value=>({value})); frame();
 check(field('coverage').textContent==='Axes 4/4 · Buttons 4/4','coverage after reconnect');
 field('reset-coverage').click(); frame();
 check(field('coverage').textContent==='Axes 0/4 · Buttons 0/4','reset coverage');
 field('live').children[4].click(); frame();
 check(field('state').textContent==='Bright' && field('live').children[4].textContent.startsWith('Button 1'),'button selection');
 pads[0].buttons[0].value=0; frame(); check(field('state').textContent==='Dark','release');
 pads=[]; frame(); check(field('state').textContent==='No signal' && field('channel').disabled && field('reset-coverage').disabled,'disconnect');
 pads=[{id:'Other',index:1,connected:true,axes:[1],buttons:[]}]; frame();
 check(field('channel').options.length===1 && field('state').textContent==='Bright' && field('coverage').textContent==='Axes 0/1 · Buttons 0/0','reconnect');
 function set(id,v){field(id).value=v;field(id).dispatchEvent(new Event('input'))}
 set('a','1 2 3'); set('b','2 3 4'); set('fps','100');
 check(field('bt').querySelectorAll('strong')[1].textContent==='20.0 ms','median');
 check(field('bt').querySelectorAll('strong')[2].textContent==='30.0 ms','P95');
 check(field('result').textContent.includes('A (Radio Bluetooth) by 10.0 ms'),'comparison');
 set('label-a','Other Bluetooth'); check(field('result').textContent.includes('A (Other Bluetooth) by 10.0 ms'),'configurable labels');
 set('a','bad'); check(field('bt').querySelector('.note').textContent.startsWith('Enter nonnegative'),'invalid trial');
 set('fps','0'); check(field('result').textContent.includes('at least 1 fps'),'invalid frame rate');
 document.documentElement.dataset.simlinkTest='passed';
} catch(e) { document.documentElement.dataset.simlinkTest='FAILED: '+e.message; }
</script>"""
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    source = (ROOT / "test-AB.html").read_text()
    page = d / "test.html"
    page.write_text(source.replace("<main>", setup+"<main>", 1).replace("</html>", checks+"</html>"))
    result = subprocess.run([browser, "--headless", "--disable-gpu", "--disable-background-networking",
                             "--no-first-run", "--user-data-dir="+str(d/"profile"),
                             "--dump-dom", page.as_uri()], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, timeout=45, check=True)
    if 'data-simlink-test="passed"' not in result.stdout:
        raise SystemExit("Browser assertions failed: "+result.stdout[:350])
print("Chromium: connection, input coverage/reset, selection, reconnect and labeled A/B statistics: OK")
