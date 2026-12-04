"""打开看板：在本仓库根目录起一个只给本机看的网页服务，浏览器开 http://127.0.0.1:8770/site/index.html
用法：python -I -X utf8 tools/serve.py
"""
import functools, http.server, webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = 8770
Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
print(f"看板：http://127.0.0.1:{PORT}/site/index.html  （Ctrl+C 停）")
try:
    webbrowser.open(f"http://127.0.0.1:{PORT}/site/index.html")
except Exception:
    pass
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
