import json, sys, ssl
from http.server import BaseHTTPRequestHandler, HTTPServer

RESP = {"jsonrpc": "2.0", "id": 1, "result": "0x1234"}

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(n) or b"{}")
        body = json.dumps(RESP).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def do_GET(self):
        # SSE：两个事件，写完整段即收尾（hub_sse 的解析器忽略 HTTP 头行，只吃字段行）
        body = (b"event: greeting\n"
                b"id: 7\n"
                b"data: hello\n"
                b"\n"
                b"data: world\n"
                b"\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True

    def log_message(self, *a):
        pass

srv = HTTPServer(("127.0.0.1", int(sys.argv[1])), H)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain(sys.argv[2], sys.argv[3])
# 与 agent_https_roundtrip 的 mock 一致：只开本层的套件，RSA_AES_256_GCM
ctx.set_ciphers("AES256-GCM-SHA384")
ctx.minimum_version = ssl.TLSVersion.TLSv1_2
ctx.maximum_version = ssl.TLSVersion.TLSv1_2
srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
srv.serve_forever()
