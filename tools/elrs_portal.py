"""One-shot localhost setup portal for the owner's local ELRS configuration."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import secrets
import threading
from urllib.parse import parse_qs
import webbrowser

if __package__:
    from . import elrs_config
else:
    import elrs_config

MAX_BODY = 8192
LIFETIME_SECONDS = 600

PAGE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SimLink · Local ELRS setup</title>
<style nonce="__NONCE__">
*{box-sizing:border-box}body{margin:0;background:#101419;color:#f0f3f5;font:16px/1.5 system-ui,sans-serif}
main{max-width:560px;margin:9vh auto;padding:28px;background:#1b222a;border:1px solid #364450;border-radius:20px}
.tag{color:#51e3cf;font:bold 12px monospace;letter-spacing:.13em}h1{font-size:30px;line-height:1.15;margin:12px 0}
p,small{color:#bdcad3}label{display:block;font-weight:600;margin:16px 0 6px}input{display:block;width:100%;padding:12px 14px;font:inherit;color:#fff;background:#10171d;border:1px solid #536474;border-radius:8px}
button{font:inherit;font-weight:600;padding:11px 16px;border:1px solid #536474;border-radius:9px;background:#10171d;color:#dbe4ea;cursor:pointer;margin:18px 8px 0 0}
button.primary{background:#51e3cf;color:#102624;border-color:#51e3cf}button:disabled{opacity:.5;cursor:default}
#status{border:1px solid #364450;border-radius:9px;padding:12px;margin:18px 0;white-space:pre-wrap}
small{display:block;font-size:13px;margin:16px 0 0}strong{color:#51e3cf}@media(max-width:600px){main{margin:12px;padding:20px}}
</style></head>
<body><main>
<div class="tag">SIMLINK / LOCAL SETUP</div>
<h1>ExpressLRS binding phrase</h1>
<p>Configure the existing binding phrase of your own simulator radio. This is <strong>not</strong> a Wi-Fi password.</p>
<p id="status" role="status" aria-live="polite">__STATE__</p>
<form id="setup" method="post" autocomplete="off">
<input type="hidden" name="csrf" value="__TOKEN__">
<label for="phrase">Binding phrase</label><input id="phrase" name="phrase" type="password" autocomplete="off" required maxlength="1024" spellcheck="false" autocapitalize="none">
<label for="confirm">Confirm binding phrase</label><input id="confirm" name="confirm" type="password" autocomplete="off" required maxlength="1024" spellcheck="false" autocapitalize="none">
<button class="primary" id="save" type="submit" disabled>Save locally</button><button type="button" id="cancel" disabled>Cancel and close</button>
</form>
<noscript><p>Enable JavaScript to use this local setup page.</p></noscript>
<small>Only this computer can access the portal. The phrase is saved as a private plaintext file outside Git; do not save it in your browser or share it. This prepares configuration only: the current firmware cannot pair with or receive ELRS. The setup service closes after save, cancel, or ten minutes.</small>
</main>
<script nonce="__NONCE__">
'use strict';
const form=document.getElementById('setup'), phrase=document.getElementById('phrase'), confirm=document.getElementById('confirm'),
      save=document.getElementById('save'), cancel=document.getElementById('cancel'), status=document.getElementById('status');
async function submit(path,body) {
  save.disabled=cancel.disabled=true;
  phrase.value=confirm.value='';
  status.textContent='Saving local configuration…';
  try {
    const reply=await fetch(path,{method:'POST',body,cache:'no-store',credentials:'omit',redirect:'error'});
    status.textContent=await reply.text();
    if(reply.ok) {form.hidden=true;return;}
  }catch{status.textContent='Setup service closed or unreachable. Reopen SimLink Setup to try again.';}
  finally{body.delete('phrase');body.delete('confirm');}
  save.disabled=cancel.disabled=false;
}
form.addEventListener('submit',event=>{
  event.preventDefault();
  submit('/save',new URLSearchParams(new FormData(form)));
});
cancel.addEventListener('click',()=>submit('/cancel',new URLSearchParams({csrf:form.elements.csrf.value})));
save.disabled=cancel.disabled=false;
</script></body></html>'''


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # Do not log request data, exception details, or the user's phrase.
        pass


def create_server(config_path):
    server = LocalServer(('127.0.0.1', 0), Handler)
    server.host = f'127.0.0.1:{server.server_address[1]}'
    server.origin = f'http://{server.host}'
    server.csrf = secrets.token_urlsafe(32)
    server.config_path = config_path
    server.finish_lock = threading.Lock()
    server.finished = False
    return server


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def log_message(self, format, *args):
        # BaseHTTPRequestHandler normally logs the request target. Never do so.
        pass

    def reply(self, status, message, *, html=False, nonce=None):
        data = message.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', ('text/html' if html else 'text/plain') + '; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store, max-age=0')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        policy = "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
        if nonce:
            policy += f"; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'"
        self.send_header('Content-Security-Policy', policy)
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(data)
        self.wfile.flush()
        self.close_connection = True

    def send_error(self, code, message=None, explain=None):
        self.reply(code, 'Invalid setup request.')

    def allowed_host(self):
        return self.headers.get_all('Host') == [self.server.host]

    def do_GET(self):
        if not self.allowed_host() or self.headers.get_all('Origin') not in (None, [self.server.origin]):
            self.reply(403, 'Only the local setup origin is allowed.')
            return
        if self.path != '/':
            self.reply(404, 'Setup page not found.')
            return
        try:
            elrs_config.load_binding(self.server.config_path)
            status = 'A local binding phrase is configured. Enter a replacement only if needed.'
        except elrs_config.ConfigError:
            status = 'No valid local binding phrase is configured.'
        nonce = secrets.token_urlsafe(24)
        page = PAGE.replace('__NONCE__', nonce).replace('__TOKEN__', self.server.csrf).replace('__STATE__', status)
        self.reply(200, page, html=True, nonce=nonce)

    def do_POST(self):
        if not self.allowed_host() or self.headers.get_all('Origin') != [self.server.origin]:
            self.reply(403, 'Only the local setup origin is allowed.')
            return
        if self.path not in ('/save', '/cancel'):
            self.reply(404, 'Setup endpoint not found.')
            return
        types = self.headers.get_all('Content-Type')
        lengths = self.headers.get_all('Content-Length')
        if (not types or len(types) != 1 or self.headers.get_content_type() != 'application/x-www-form-urlencoded'
                or self.headers.get_content_charset() not in (None, 'utf-8')
                or not lengths or len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit()
                or self.headers.get('Transfer-Encoding') is not None):
            self.reply(400, 'Invalid setup request.')
            return
        try:
            length = int(lengths[0])
            if not 0 < length <= MAX_BODY:
                raise ValueError
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError
            fields = parse_qs(body.decode('ascii'), keep_blank_values=True, strict_parsing=True,
                              max_num_fields=3, encoding='utf-8', errors='strict')
            expected = {'csrf', 'phrase', 'confirm'} if self.path == '/save' else {'csrf'}
            if set(fields) != expected or any(len(values) != 1 for values in fields.values()):
                raise ValueError
        except (ValueError, UnicodeError, OSError):
            self.reply(400, 'Invalid setup form.')
            return
        if not secrets.compare_digest(fields['csrf'][0].encode(), self.server.csrf.encode()):
            self.reply(403, 'The setup session changed. Reopen the setup page.')
            return
        with self.server.finish_lock:
            if self.server.finished:
                self.reply(409, 'This setup session is already closed.')
                return
            if self.path == '/save':
                phrase, confirm = fields['phrase'][0], fields['confirm'][0]
                if phrase != confirm:
                    self.reply(400, 'Binding phrases do not match. Both fields were cleared; try again.')
                    return
                try:
                    elrs_config.save_binding(self.server.config_path, phrase)
                except elrs_config.ConfigError as exc:
                    self.reply(400, str(exc))
                    return
                message = 'ELRS binding phrase saved locally. Setup is closed; no radio or board was contacted.'
            else:
                message = 'Setup closed. No configuration was changed.'
            self.server.finished = True
        try:
            self.reply(200, message)
        finally:
            self.server.shutdown()


def main(argv=None):
    parser = elrs_config.PrivateArgumentParser(description=__doc__)
    parser.error_hint = 'Only --no-browser is supported. Enter the phrase in the browser portal.'
    parser.add_argument('--no-browser', action='store_true', help='Print the local setup URL without opening a browser.')
    args = parser.parse_args(argv)
    with create_server(elrs_config.default_path()) as server:
        print(f'Open {server.origin}/ for SimLink local setup.', flush=True)
        if not args.no_browser:
            threading.Thread(target=webbrowser.open, args=(server.origin + '/',), daemon=True).start()
        def expire():
            with server.finish_lock:
                server.finished = True
            server.shutdown()

        timer = threading.Timer(LIFETIME_SECONDS, expire)
        timer.daemon = True
        timer.start()
        try:
            server.serve_forever(poll_interval=.1)
        except KeyboardInterrupt:
            pass
        finally:
            timer.cancel()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
