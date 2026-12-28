#!/usr/bin/env python3
"""A Loki in front of the e2e's Loki that wants credentials.

Forwards a push to the real Loki only when the Authorization header is exactly
one of the allowed values and X-Scope-OrgID is exactly the expected tenant;
401 otherwise. The comparison is exact, so a password or token file with a
stray newline fails here as it would at Grafana Cloud. The real Loki runs
without auth and ignores the tenant, so this is where both are proven.

Usage: loki-auth-proxy.py [--tls <cert.pem> <key.pem>] <port> <upstream base url> <tenant> <authorization>...
With --tls it speaks HTTPS with that certificate, and a client that does not
trust the certificate's CA never gets as far as sending a request.
Logs every request's verdict to stderr: "forwarded <n>" names which allowed
value matched, so the e2e can tell basic auth from a bearer token.
"""
import ssl
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

ARGS = sys.argv[1:]
TLS = None
if ARGS[0] == "--tls":
    TLS = ARGS[1:3]
    ARGS = ARGS[3:]
PORT = int(ARGS[0])
UPSTREAM = ARGS[1].rstrip("/")
TENANT = ARGS[2]
ALLOWED = ARGS[3:]


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        auth = self.headers.get("Authorization", "")
        tenant = self.headers.get("X-Scope-OrgID", "")
        if auth not in ALLOWED or tenant != TENANT:
            self.send_response(401)
            self.send_header("Content-Length", "0")
            self.end_headers()
            sys.stderr.write(f"proxy: 401 (Authorization={auth!r}, X-Scope-OrgID={tenant!r})\n")
            return
        headers = {k: v for k, v in self.headers.items() if k.lower() in ("content-type", "content-encoding")}
        req = urllib.request.Request(UPSTREAM + self.path, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                status = r.status
        except urllib.error.HTTPError as e:
            status = e.code
        except OSError as e:
            sys.stderr.write(f"proxy: upstream {UPSTREAM} unreachable: {e}\n")
            status = 502
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()
        sys.stderr.write(f"proxy: forwarded {ALLOWED.index(auth)} -> {status}\n")

    def log_message(self, *_):
        pass


server = HTTPServer(("0.0.0.0", PORT), Handler)
if TLS:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(*TLS)
    # The handshake happens in accept(); one that fails raises an OSError there,
    # which the server skips, and it goes on to the next connection.
    server.socket = context.wrap_socket(server.socket, server_side=True)
server.serve_forever()
