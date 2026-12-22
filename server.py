"""1Z0-830 擬真測驗伺服器：啟動即在背景搜尋並生成今日題庫，瀏覽器開 http://localhost:8830"""
from __future__ import annotations

import json
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from generator import Progress, build_bank

PORT = 8830
STATIC = Path(__file__).parent / "static"
progress = Progress()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def log_message(self, *_):  # 安靜模式
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/status":
            return self._json({"stage": progress.stage, "message": progress.message})
        if self.path == "/api/exam":
            if progress.bank is None:
                return self._json({"error": "題庫尚未就緒"}, 503)
            return self._json(progress.bank)
        return super().do_GET()


def main():
    ThreadingHTTPServer.allow_reuse_address = False  # Windows 上避免兩個實例同時綁同一個 port
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"port {PORT} 已被使用：系統可能已經在執行，請直接開 http://localhost:{PORT}", flush=True)
        webbrowser.open(f"http://localhost:{PORT}")
        return
    threading.Thread(target=build_bank, args=(progress,), daemon=True).start()
    url = f"http://localhost:{PORT}"
    print(f"1Z0-830 擬真測驗已啟動：{url}  （Ctrl+C 結束）", flush=True)
    webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
