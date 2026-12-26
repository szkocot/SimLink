"""Exercise the local portal over HTTP; never use a real binding phrase."""
import contextlib
import http.client
import io
from pathlib import Path
import re
import sys
import tempfile
import threading
import unittest
import urllib.parse
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import elrs_config, elrs_portal

PHRASE = 'Synthetic browser fixture 42 '


class Portal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Path(self.tmp.name) / 'private' / 'elrs-binding.json'
        self.server = elrs_portal.create_server(self.config)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': .02})
        self.thread.start()
        self.addCleanup(self.close_server)
        self.port = self.server.server_address[1]
        self.host = f'127.0.0.1:{self.port}'
        self.origin = 'http://' + self.host
        self.assertEqual(self.server.server_address[0], '127.0.0.1')
        response, page = self.request('GET', '/')
        self.assertEqual(response.status, 200)
        self.assertIn('type="password"', page)
        self.assertIn("Cache-Control", dict(response.getheaders()))
        self.assertIn("no-store", response.getheader('Cache-Control'))
        self.assertIn("frame-ancestors 'none'", response.getheader('Content-Security-Policy'))
        self.token = re.search(r'name="csrf" value="([^"]+)"', page).group(1)

    def close_server(self):
        if self.thread.is_alive():
            self.server.shutdown()
        self.thread.join(3)
        self.server.server_close()
        self.assertFalse(self.thread.is_alive())

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3)
        try:
            h = {'Host': self.host}
            if headers: h.update(headers)
            conn.request(method, path, body=body, headers=h)
            resp = conn.getresponse()
            return resp, resp.read().decode('utf-8')
        finally:
            conn.close()

    def save(self, data=None, headers=None):
        body = urllib.parse.urlencode(data if data is not None else {
            'csrf': self.token, 'phrase': PHRASE, 'confirm': PHRASE}, doseq=True)
        h = {'Origin': self.origin, 'Content-Type': 'application/x-www-form-urlencoded'}
        if headers: h.update(headers)
        return self.request('POST', '/save', body, h)

    def test_strict_host_origin_csrf_and_no_leak(self):
        output = io.StringIO()
        with contextlib.redirect_stderr(output), contextlib.redirect_stdout(output):
            for method, path, headers in (('GET', '/', {'Host':'evil.example'}),
                                          ('GET', '/', {'Origin':'https://evil.example'}),
                                          ('GET', '/?phrase='+urllib.parse.quote(PHRASE), {})):
                with self.subTest(method=method,path=path):
                    resp, text = self.request(method,path,headers=headers)
                    self.assertGreaterEqual(resp.status, 400)
                    self.assertNotIn(PHRASE, text)
            for data, headers in ((None, {'Origin':'https://evil.example'}),
                                  (None, {'Host':'evil.example'}),
                                  (None, {'Origin':'null'}),
                                  (None, {'Content-Type':'text/plain'}),
                                  (None, {'Content-Type':'application/x-www-form-urlencoded; charset=latin-1'}),
                                  ({'csrf':'wrong','phrase':PHRASE,'confirm':PHRASE}, {}),
                                  ({'csrf':self.token,'phrase':PHRASE,'confirm':'mismatch'}, {}),
                                  ({'csrf':self.token,'phrase':[PHRASE, 'other'],'confirm':PHRASE}, {})):
                resp,text = self.save(data, headers)
                self.assertGreaterEqual(resp.status, 400)
                self.assertNotIn(PHRASE, text)
            # Missing Origin must also be rejected, even with a valid token.
            body=urllib.parse.urlencode({'csrf':self.token,'phrase':PHRASE,'confirm':PHRASE})
            resp,text=self.request('POST','/save',body,{'Content-Type':'application/x-www-form-urlencoded'})
            self.assertGreaterEqual(resp.status,400)
            # Duplicate Host headers must never be treated as an allowed host.
            conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3)
            try:
                conn.putrequest('GET','/',skip_host=True)
                conn.putheader('Host',self.host)
                conn.putheader('Host','evil.example')
                conn.endheaders()
                response=conn.getresponse(); response.read()
                self.assertEqual(response.status,403)
            finally:
                conn.close()
            self.assertFalse(self.config.exists())
        self.assertNotIn(PHRASE, output.getvalue())

    def test_success_and_automatic_shutdown(self):
        resp, text = self.save()
        self.assertEqual(resp.status, 200)
        self.assertNotIn(PHRASE, text)
        self.assertIn('saved', text)
        self.assertEqual(elrs_config.load_binding(self.config), PHRASE)
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)
        self.thread.join(3)
        self.assertFalse(self.thread.is_alive())

    def test_cancel_does_not_change_config(self):
        elrs_config.save_binding(self.config, PHRASE)
        response,page=self.request('GET','/')
        self.assertIn('A local binding phrase is configured',page)
        self.assertNotIn(PHRASE,page)
        self.assertIsNone(response.getheader('Set-Cookie'))
        body=urllib.parse.urlencode({'csrf':self.token})
        resp,text=self.request('POST','/cancel',body,{'Origin':self.origin,'Content-Type':'application/x-www-form-urlencoded'})
        self.assertEqual(resp.status,200)
        self.assertNotIn(PHRASE,text)
        self.assertEqual(elrs_config.load_binding(self.config),PHRASE)
        self.thread.join(3)
        self.assertFalse(self.thread.is_alive())


class Lifecycle(unittest.TestCase):
    def test_expired_portal_closes_without_saving(self):
        with tempfile.TemporaryDirectory() as temp:
            config=Path(temp)/'private'/'elrs-binding.json'
            out=io.StringIO()
            with patch.object(elrs_portal, 'LIFETIME_SECONDS', .1), \
                 patch.object(elrs_config, 'default_path', return_value=config), \
                 contextlib.redirect_stdout(out):
                self.assertEqual(elrs_portal.main(['--no-browser']),0)
            port=int(re.search(r'127\.0\.0\.1:(\d+)',out.getvalue()).group(1))
            conn=http.client.HTTPConnection('127.0.0.1',port,timeout=1)
            try:
                with self.assertRaises(OSError):
                    conn.request('GET','/')
            finally:
                conn.close()
            self.assertFalse(config.exists())


if __name__ == '__main__':
    unittest.main()
