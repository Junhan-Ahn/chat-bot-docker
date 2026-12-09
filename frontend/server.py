"""Static frontend and same-origin proxy to FastAPI."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import json
import os

ROOT = Path(__file__).resolve().parent
BACKEND = os.environ.get('CHATBOT_BACKEND', 'http://127.0.0.1:8000').rstrip('/')

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        if self.path == '/api/health':
            return self.proxy('GET', '/health')
        request = urlsplit(self.path)
        if request.path == '/api/document':
            return self.proxy('GET', '/document?' + request.query)
        if request.path.startswith('/api/'):
            return self.error_json(404, 'Unknown API endpoint')
        return super().do_GET()

    def do_POST(self):
        if self.path == '/api/chat':
            return self.proxy('POST', '/chat')
        return self.error_json(404, 'Unknown API endpoint')

    def error_json(self, status, message):
        body = json.dumps({'detail': message}, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def proxy(self, method, path):
        payload = None
        if method == 'POST':
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if size <= 0 or size > 65536:
                    return self.error_json(413, 'Invalid request size')
                payload = self.rfile.read(size)
                obj = json.loads(payload.decode('utf-8'))
                if not isinstance(obj, dict) or not isinstance(obj.get('question'), str):
                    return self.error_json(400, 'question must be a string')
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
                return self.error_json(400, 'Invalid JSON')
        req = Request(BACKEND + path, data=payload, method=method,
                      headers={'Content-Type': 'application/json; charset=utf-8'} if payload else {})
        try:
            with urlopen(req, timeout=180) as resp:
                data = resp.read()
                status = resp.status
        except HTTPError as exc:
            status = exc.code
            data = exc.read()
        except (URLError, TimeoutError) as exc:
            return self.error_json(502, f'AI 서버 연결 실패: {exc}')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

if __name__ == '__main__':
    host = os.environ.get('CHATBOT_FRONTEND_HOST', '127.0.0.1')
    port = int(os.environ.get('CHATBOT_FRONTEND_PORT', '8080'))

    with ThreadingHTTPServer((host, port), Handler) as server:
        print(f'서울에너지공사 챗봇 프런트엔드: http://{host}:{server.server_port}')
        print('AI 백엔드:', BACKEND)
        server.serve_forever()
